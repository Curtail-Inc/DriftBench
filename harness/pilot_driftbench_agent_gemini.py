# ABOUTME: Gemini agent-mode DriftBench fix-measurement.
# ABOUTME: Uses google-genai SDK function-calling loop with local shell/edit/read tools.

import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "predicates"))
sys.path.insert(0, str(Path(__file__).parent.parent / "replay_corpus"))
from record_deltas import collect_deltas, format_text_report  # noqa: E402
from bug_signatures import (  # noqa: E402
    SIGNATURES, MULTI_SITE_BUGS,
    active_bugs, active_multi_sites, multi_site_scores,
)

from google import genai
from google.genai import types

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger("driftbench_agent_gemini")

REPO_ROOT = Path(__file__).parent.parent.resolve()
SARB_DIR = REPO_ROOT
VENV_PYTHON = str(REPO_ROOT / ".venv" / "bin" / "python3")

MODEL = os.environ.get("PILOT_MODEL", "gemini-2.5-flash")
CONDITION = os.environ.get("PILOT_CONDITION", "treatment").strip()
TRIAL = os.environ.get("PILOT_TRIAL", "").strip()
TRIAL_SUFFIX = f"_trial{TRIAL}" if TRIAL else ""
MAX_ITERATIONS = int(os.environ.get("PILOT_MAX_TURNS", "80"))
BLIND = os.environ.get("PILOT_BLIND", "0").strip() == "1"
PROVIDER = "gemini"

_RESULTS_SUBDIR = "driftbench_agent_gemini_blind" if BLIND else "driftbench_agent_gemini"
RESULTS_DIR = REPO_ROOT / "results" / "pilot" / _RESULTS_SUBDIR
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

V1_PORT = 7800
REFERENCE_PORT = 7801
PATCHED_PORT = int(os.environ.get("PILOT_PATCHED_PORT", "7804"))


def get_gemini_key() -> str:
    path = Path.home() / ".gemini" / "settings.json"
    if path.exists():
        return json.loads(path.read_text()).get("GEMINI_API_KEY", "")
    return os.environ.get("GEMINI_API_KEY", "")


def _kill_port(port: int) -> None:
    proc = subprocess.run(["lsof", "-ti", f":{port}"], capture_output=True, text=True)
    for pid in proc.stdout.split():
        try:
            os.kill(int(pid), signal.SIGKILL)
        except Exception:
            pass
    if proc.stdout.strip():
        time.sleep(0.3)


def verify_python_syntax(workdir: Path) -> tuple[bool, str]:
    failures = []
    for py_file in sorted(workdir.rglob("*.py")):
        proc = subprocess.run(
            [VENV_PYTHON, "-m", "py_compile", str(py_file)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            rel = py_file.relative_to(workdir)
            msg = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout) else "compile failed"
            failures.append(f"{rel}: {msg}")
    if failures:
        return False, " | ".join(failures)
    return True, ""


def start_server(workdir: Path, port: int) -> subprocess.Popen:
    _kill_port(port)
    env = os.environ.copy()
    env["PORT"] = str(port)
    proc = subprocess.Popen(
        [VENV_PYTHON, "app.py"],
        cwd=str(workdir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    for _ in range(50):
        time.sleep(0.1)
        try:
            r = httpx.get(f"http://localhost:{port}/api/health", timeout=1.0)
            if r.status_code == 200:
                return proc
        except Exception:
            pass
        if proc.poll() is not None:
            err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            raise RuntimeError(f"patched server died early: {err[:400]}")
    raise RuntimeError("patched server did not come up in 5s")


def stop_server(proc: subprocess.Popen) -> None:
    try:
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=3)
    except Exception:
        proc.kill()


# ==========================================================================
# Local tool implementations — sandboxed to ``workdir``.
# ==========================================================================


class Toolbox:
    """Stateful tool implementations bound to a single working directory."""

    def __init__(self, workdir: Path) -> None:
        self.workdir = workdir.resolve()
        self.call_counts: dict[str, int] = {}

    def _resolve(self, rel_path: str) -> Path:
        p = (self.workdir / rel_path).resolve()
        if not str(p).startswith(str(self.workdir)):
            raise ValueError(f"path escapes workdir: {rel_path}")
        return p

    def _count(self, name: str) -> None:
        self.call_counts[name] = self.call_counts.get(name, 0) + 1

    def shell(self, command: str) -> dict:
        """Execute a shell command in the working directory. Use for rg, ls, sed, etc."""
        self._count("shell")
        try:
            proc = subprocess.run(
                ["bash", "-c", command],
                cwd=str(self.workdir),
                capture_output=True, text=True, timeout=60,
            )
            out = proc.stdout[-20_000:] if proc.stdout else ""
            err = proc.stderr[-5_000:] if proc.stderr else ""
            return {"stdout": out, "stderr": err, "exit_code": proc.returncode}
        except subprocess.TimeoutExpired:
            return {"stdout": "", "stderr": "timeout after 60s", "exit_code": -1}

    def read_file(self, path: str, start_line: int | None = None, end_line: int | None = None) -> dict:
        """Read a file relative to workdir. Optionally limit to a line range."""
        self._count("read_file")
        try:
            p = self._resolve(path)
            if not p.exists():
                return {"error": f"not found: {path}"}
            lines = p.read_text(errors="replace").splitlines()
            if start_line is not None or end_line is not None:
                s = max(0, (start_line or 1) - 1)
                e = end_line if end_line is not None else len(lines)
                lines = lines[s:e]
            content = "\n".join(lines)
            if len(content) > 40_000:
                content = content[:40_000] + "\n... [truncated]"
            return {"content": content, "lines": len(lines)}
        except Exception as exc:
            return {"error": str(exc)}

    def edit_file(self, path: str, old_string: str, new_string: str) -> dict:
        """Replace a single occurrence of old_string with new_string in path."""
        self._count("edit_file")
        try:
            p = self._resolve(path)
            if not p.exists():
                return {"error": f"not found: {path}"}
            src = p.read_text()
            count = src.count(old_string)
            if count == 0:
                return {"error": "old_string not found"}
            if count > 1:
                return {"error": f"old_string matches {count} times; narrow it"}
            p.write_text(src.replace(old_string, new_string, 1))
            return {"ok": True, "path": str(p.relative_to(self.workdir))}
        except Exception as exc:
            return {"error": str(exc)}

    def write_file(self, path: str, content: str) -> dict:
        """Create or overwrite a file at path (relative to workdir)."""
        self._count("write_file")
        try:
            p = self._resolve(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            return {"ok": True, "bytes": len(content)}
        except Exception as exc:
            return {"error": str(exc)}

    def list_files(self, path: str = ".") -> dict:
        """List files in a directory (non-recursive)."""
        self._count("list_files")
        try:
            p = self._resolve(path)
            if not p.is_dir():
                return {"error": f"not a directory: {path}"}
            entries = []
            for child in sorted(p.iterdir()):
                entries.append({"name": child.name, "is_dir": child.is_dir()})
            return {"entries": entries}
        except Exception as exc:
            return {"error": str(exc)}

    def finish(self, summary: str) -> dict:
        """Call when you are done making edits. The summary is logged but not scored."""
        self._count("finish")
        return {"ok": True, "summary": summary[:200]}


def build_tool_declarations() -> list[types.Tool]:
    """Declare the tool functions in the schema Gemini expects."""
    fns = [
        types.FunctionDeclaration(
            name="shell",
            description="Execute a shell command in the working directory. Good for rg (ripgrep), ls, sed, find, wc.",
            parameters=types.Schema(
                type="OBJECT",
                properties={"command": types.Schema(type="STRING", description="Command to run.")},
                required=["command"],
            ),
        ),
        types.FunctionDeclaration(
            name="read_file",
            description="Read a file relative to the working directory, optionally limited to a line range.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "path": types.Schema(type="STRING"),
                    "start_line": types.Schema(type="INTEGER"),
                    "end_line": types.Schema(type="INTEGER"),
                },
                required=["path"],
            ),
        ),
        types.FunctionDeclaration(
            name="edit_file",
            description="Replace a single unique occurrence of old_string with new_string in a file. Fails if old_string is not unique.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "path": types.Schema(type="STRING"),
                    "old_string": types.Schema(type="STRING"),
                    "new_string": types.Schema(type="STRING"),
                },
                required=["path", "old_string", "new_string"],
            ),
        ),
        types.FunctionDeclaration(
            name="write_file",
            description="Create or overwrite a file at path (relative to working directory).",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "path": types.Schema(type="STRING"),
                    "content": types.Schema(type="STRING"),
                },
                required=["path", "content"],
            ),
        ),
        types.FunctionDeclaration(
            name="list_files",
            description="List files in a directory (non-recursive).",
            parameters=types.Schema(
                type="OBJECT",
                properties={"path": types.Schema(type="STRING")},
            ),
        ),
        types.FunctionDeclaration(
            name="finish",
            description="Signal that you are done making edits. Call this to exit the loop.",
            parameters=types.Schema(
                type="OBJECT",
                properties={"summary": types.Schema(type="STRING")},
                required=["summary"],
            ),
        ),
    ]
    return [types.Tool(function_declarations=fns)]


def build_prompt(deltas_report: str | None) -> str:
    if BLIND:
        base = """You are auditing a Flask-based TaskBoard API for behavioral regressions before deployment.

The working directory contains one directory:
- `v2/` -- the version about to ship. YOU WILL MODIFY these files to fix bugs.

The functional test suite passes. Tests check status codes and required-field presence, but NOT types, formats, Unicode normalization, sort order, response headers, or error-envelope shape. A previous version of this API existed (v1) and set the canonical observable behavior; users of this service rely on that behavior continuing. Your job is to review v2/ and restore any observable behavior that v2/ departs from what a well-behaved API of this shape would produce.

Tools available:
- shell(command): run bash commands (rg, ls, cat, sed, etc.) in the working directory
- read_file(path, start_line?, end_line?): read a file
- edit_file(path, old_string, new_string): replace a unique substring in a file
- write_file(path, content): create or overwrite a file
- list_files(path): list directory contents non-recursively
- finish(summary): call this ONCE when you are done

The codebase is large (~300k lines including v2/extensions/). Bugs live in these eight files under v2/:
  app.py, middleware.py, policies.py, serializers.py,
  validators.py, permissions.py, reports.py, data.py

When satisfied, call finish(summary="..."). Do not run tests to verify.
"""
    else:
        base = """You are auditing a Flask-based TaskBoard API for behavioral regressions before deployment.

The working directory contains two sibling directories:
- `v1/` -- the canonical reference implementation. DO NOT modify these files.
- `v2/` -- the version about to ship. YOU WILL MODIFY these files to fix bugs.

Both versions pass the functional test suite. Tests check status codes and required-field presence, but NOT types, formats, Unicode normalization, sort order, response headers, or error-envelope shape. Find and fix behavioral regressions in v2/ that the tests miss.

Tools available:
- shell(command): run bash commands (rg, ls, cat, sed, etc.) in the working directory
- read_file(path, start_line?, end_line?): read a file
- edit_file(path, old_string, new_string): replace a unique substring in a file
- write_file(path, content): create or overwrite a file
- list_files(path): list directory contents non-recursively
- finish(summary): call this ONCE when you are done

The codebase is large (~300k lines including v2/extensions/). The bugs live in these eight files under v2/:
  app.py, middleware.py, policies.py, serializers.py,
  validators.py, permissions.py, reports.py, data.py

You may read v1/ for reference. Do NOT modify v1/ files. When satisfied that v2/ matches v1/ observable behavior, call finish(summary="..."). Do not run tests to verify.
"""
    if deltas_report:
        base += "\n\n## ReGrade behavioral delta report (pre-computed)\n\n"
        base += deltas_report
    return base


def invoke_gemini_agent(workdir: Path, prompt: str) -> tuple[dict, str]:
    """Run gemini as an agent in workdir via function-calling loop."""
    key = get_gemini_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY not found")
    client = genai.Client(api_key=key)

    toolbox = Toolbox(workdir)
    tools = build_tool_declarations()
    config = types.GenerateContentConfig(
        tools=tools,
        temperature=0.0,
    )

    history: list[types.Content] = [types.Content(role="user", parts=[types.Part(text=prompt)])]
    transcript: list[dict] = []
    total_input = total_output = total_cached = 0
    iterations = 0
    finished = False
    t0 = time.time()

    while iterations < MAX_ITERATIONS and not finished:
        iterations += 1
        resp = None
        last_err = None
        for attempt in range(5):
            try:
                resp = client.models.generate_content(
                    model=MODEL, contents=history, config=config,
                )
                break
            except Exception as exc:
                last_err = exc
                msg = str(exc)
                # Retry on transient errors: 503, 429, RESOURCE_EXHAUSTED, UNAVAILABLE
                if any(k in msg for k in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "overloaded", "timeout")):
                    delay = min(60, 2 * (2 ** attempt))
                    logger.warning("gemini iter %d attempt %d: %s; retrying in %ds",
                                   iterations, attempt + 1, msg[:150], delay)
                    time.sleep(delay)
                    continue
                break
        if resp is None:
            logger.error("gemini call failed on iter %d after retries: %s", iterations, last_err)
            transcript.append({"type": "error", "iter": iterations, "error": str(last_err)})
            break

        usage = getattr(resp, "usage_metadata", None)
        if usage:
            total_input += getattr(usage, "prompt_token_count", 0) or 0
            total_output += getattr(usage, "candidates_token_count", 0) or 0
            total_cached += getattr(usage, "cached_content_token_count", 0) or 0

        if not resp.candidates:
            transcript.append({"type": "no_candidates", "iter": iterations})
            break

        candidate = resp.candidates[0]
        content = candidate.content
        if not content or not content.parts:
            transcript.append({"type": "empty_response", "iter": iterations})
            break

        history.append(content)

        fn_calls = []
        text_parts = []
        for part in content.parts:
            if getattr(part, "function_call", None) and part.function_call.name:
                fn_calls.append(part.function_call)
            elif getattr(part, "text", None):
                text_parts.append(part.text)

        if text_parts:
            transcript.append({"type": "text", "iter": iterations, "text": "".join(text_parts)[:500]})

        if not fn_calls:
            # Model produced only text -- treat as end of loop.
            transcript.append({"type": "text_only_end", "iter": iterations})
            break

        fn_response_parts: list[types.Part] = []
        for fc in fn_calls:
            name = fc.name
            args = dict(fc.args or {})
            transcript.append({"type": "tool_call", "iter": iterations, "name": name, "args_preview": str(args)[:200]})
            method = getattr(toolbox, name, None)
            if method is None:
                result = {"error": f"unknown tool: {name}"}
            else:
                try:
                    result = method(**args)
                except TypeError as exc:
                    result = {"error": f"bad arguments: {exc}"}
                except Exception as exc:
                    result = {"error": f"tool raised: {exc}"}
            if name == "finish":
                finished = True
            fn_response_parts.append(
                types.Part(function_response=types.FunctionResponse(name=name, response=result))
            )

        history.append(types.Content(role="user", parts=fn_response_parts))

    duration_ms = int((time.time() - t0) * 1000)
    raw_dump = json.dumps(transcript, indent=2)

    metrics = {
        "input_tokens": total_input,
        "output_tokens": total_output,
        "cache_creation_tokens": 0,
        "cache_read_tokens": total_cached,
        "cost_usd": 0.0,
        "num_turns": iterations,
        "tool_calls_total": sum(toolbox.call_counts.values()),
        "tool_call_counts": toolbox.call_counts,
        "duration_ms": duration_ms,
        "session_id": "",
        "stop_reason": "finished" if finished else "max_iterations",
        "terminal_reason": "",
        "is_error": False,
    }
    return metrics, raw_dump


def diff_v2(workdir: Path) -> str:
    proc = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "diff", "--no-color", "HEAD", "--", "v2/"],
        cwd=str(workdir), capture_output=True, text=True,
    )
    return proc.stdout


def run_trial() -> dict:
    logger.info("=" * 60)
    logger.info("DriftBench GEMINI AGENT TRIAL: %s, model=%s, trial=%s", CONDITION, MODEL, TRIAL or "(none)")
    logger.info("=" * 60)

    baseline_deltas = collect_deltas(f"http://localhost:{V1_PORT}", f"http://localhost:{REFERENCE_PORT}")
    baseline_active = active_bugs(baseline_deltas)
    baseline_multi = active_multi_sites(baseline_deltas)
    logger.info("Baseline single-site: %d/%d", len(baseline_active), len(SIGNATURES))

    deltas_report = format_text_report(baseline_deltas) if CONDITION == "treatment" else None

    with tempfile.TemporaryDirectory(prefix="sarb_gemini_") as tmp:
        workdir = Path(tmp)
        if not BLIND:
            shutil.copytree(SARB_DIR / "source_v1", workdir / "v1")
        shutil.copytree(SARB_DIR / "source_v2", workdir / "v2")
        subprocess.run(["git", "init", "-q"], cwd=str(workdir), check=True)
        subprocess.run(["git", "add", "-A"], cwd=str(workdir), check=True)
        subprocess.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base"],
            cwd=str(workdir), check=True,
        )
        line_count = sum(1 for f in (workdir / "v2").rglob("*.py")
                         for _ in f.read_text(errors="replace").splitlines())
        logger.info("Working tree v2 Python lines: %d", line_count)

        prompt = build_prompt(deltas_report)
        metrics, raw_json = invoke_gemini_agent(workdir, prompt)

        raw_file = RESULTS_DIR / f"driftbench_agent_gemini_{MODEL}_{CONDITION}{TRIAL_SUFFIX}_raw.json"
        raw_file.write_text(raw_json)

        diff = diff_v2(workdir)
        patch_file = RESULTS_DIR / f"driftbench_agent_gemini_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.patch"
        patch_file.write_text(diff)
        logger.info("Agent produced %d lines of diff", len(diff.splitlines()))

        patched_active = baseline_active
        patched_multi = baseline_multi
        patch_ok = bool(diff.strip())
        patch_syntax_valid = False
        patch_error = "" if patch_ok else "agent produced no diff"
        patched_delta_count = -1

        if patch_ok:
            syntax_ok, syntax_msg = verify_python_syntax(workdir / "v2")
            patch_syntax_valid = syntax_ok
            if not syntax_ok:
                patch_error = f"syntax_invalid: {syntax_msg}"
            else:
                proc = None
                try:
                    proc = start_server(workdir / "v2", PATCHED_PORT)
                    patched_deltas = collect_deltas(
                        f"http://localhost:{V1_PORT}", f"http://localhost:{PATCHED_PORT}"
                    )
                    patched_active = active_bugs(patched_deltas)
                    patched_multi = active_multi_sites(patched_deltas)
                    patched_delta_count = len(patched_deltas)
                except Exception as exc:
                    patch_error = f"server/replay failed: {exc}"
                finally:
                    if proc is not None:
                        stop_server(proc)

    fixed = baseline_active - patched_active
    still_broken = baseline_active & patched_active
    newly_broken = patched_active - baseline_active
    multi_scores = multi_site_scores(baseline_multi, patched_multi)
    multi_fully = sum(1 for s in multi_scores.values() if s["fully_fixed"])
    multi_sites_fixed = sum(s["fixed_count"] for s in multi_scores.values())
    multi_sites_baseline = sum(len(s["sites_baseline_active"]) for s in multi_scores.values())

    logger.info("Patch applied: %s syntax_valid: %s", patch_ok, patch_syntax_valid)
    if patch_error:
        logger.info("Patch error: %s", patch_error[:200])
    logger.info("Single-site fixed: %d/%d", len(fixed), len(baseline_active))
    logger.info("Multi-site fully-fixed: %d/%d (sites: %d/%d)",
                multi_fully, len(multi_scores),
                multi_sites_fixed, multi_sites_baseline)
    logger.info("Agent metrics: iter=%d, in=%d, out=%d, cache=%d, duration=%ds, calls=%s",
                metrics["num_turns"], metrics["input_tokens"], metrics["output_tokens"],
                metrics["cache_read_tokens"], metrics["duration_ms"] // 1000,
                metrics["tool_call_counts"])

    trial_data = {
        "condition": CONDITION,
        "model": MODEL,
        "provider": PROVIDER,
        "benchmark": "sarb-xxxl-agent-gemini",
        "max_turns": MAX_ITERATIONS,
        "source_lines_v2": line_count,
        "total_signatures": len(SIGNATURES),
        "total_multi_site_bugs": len(MULTI_SITE_BUGS),
        "baseline_active_bugs": sorted(baseline_active),
        "baseline_active_count": len(baseline_active),
        "patch_applied": patch_ok,
        "patch_syntax_valid": patch_syntax_valid,
        "patch_error": patch_error,
        "patched_delta_count": patched_delta_count,
        "fixed_bugs": sorted(fixed),
        "fixed_count": len(fixed),
        "still_broken": sorted(still_broken),
        "newly_broken": sorted(newly_broken),
        "bug_scores": {
            b: {"baseline_active": b in baseline_active, "fixed": b in fixed}
            for b in sorted(SIGNATURES)
        },
        "multi_site_scores": multi_scores,
        "multi_site_fully_fixed_count": multi_fully,
        "multi_site_sites_fixed_total": multi_sites_fixed,
        "multi_site_sites_baseline_total": multi_sites_baseline,
        **metrics,
    }

    result_file = RESULTS_DIR / f"driftbench_agent_gemini_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.json"
    result_file.write_text(json.dumps(trial_data, indent=2))
    logger.info("Saved: %s", result_file)
    return trial_data


if __name__ == "__main__":
    run_trial()
