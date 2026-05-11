# ABOUTME: Agent-mode DriftBench fix-measurement (Gemini via OpenRouter, BYOK fallback for AI-Studio quota).
# ABOUTME: Invokes Gemini via OpenRouter's OpenAI-compatible API in a function-calling loop.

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
from openai import OpenAI
from openai import APIError, RateLimitError

sys.path.insert(0, str(Path(__file__).parent.parent / "predicates"))
sys.path.insert(0, str(Path(__file__).parent.parent / "replay_corpus"))
from record_deltas import collect_deltas, format_text_report  # noqa: E402
from bug_signatures import (  # noqa: E402
    SIGNATURES, MULTI_SITE_BUGS,
    active_bugs, active_multi_sites, multi_site_scores,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger("driftbench_agent_gemini_openrouter")

REPO_ROOT = Path(__file__).parent.parent.resolve()
SARB_DIR = REPO_ROOT
VENV_PYTHON = str(REPO_ROOT / ".venv" / "bin" / "python3")

MODEL = os.environ.get("PILOT_MODEL", "gemini-3.1-pro-preview")
MODEL_ID_MAP = {
    "gemini-3.1-pro-preview": "google/gemini-3.1-pro-preview",
    "gemini-3-flash-preview": "google/gemini-3-flash-preview",
}
MODEL_ID = MODEL_ID_MAP.get(MODEL, MODEL)

CONDITION = os.environ.get("PILOT_CONDITION", "treatment").strip()
TRIAL = os.environ.get("PILOT_TRIAL", "").strip()
TRIAL_SUFFIX = f"_trial{TRIAL}" if TRIAL else ""
MAX_TURNS = int(os.environ.get("PILOT_MAX_TURNS", "150"))
BLIND = os.environ.get("PILOT_BLIND", "0").strip() == "1"
PROVIDER = "openrouter-gemini"

_RESULTS_SUBDIR = "driftbench_agent_gemini_openrouter_blind" if BLIND else "driftbench_agent_gemini_openrouter"
RESULTS_DIR = REPO_ROOT / "results" / "pilot" / _RESULTS_SUBDIR
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

V1_PORT = 7800
REFERENCE_PORT = 7801
PATCHED_PORT = int(os.environ.get("PILOT_PATCHED_PORT", "7810"))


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


def build_prompt(deltas_report: str | None) -> str:
    """Construct the agent prompt — matches the AI-Studio Gemini pilot for harness parity."""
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


# Tool schema for OpenAI-compatible function calling.
# Mirrors pilot_driftbench_agent_gemini.py's tool surface so AI-Studio-direct
# and OpenRouter-route trials can be combined into one n=3 cell.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Execute a shell command in the working directory. Good for rg (ripgrep), ls, sed, find, wc.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string", "description": "Command to run."}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file relative to the working directory, optionally limited to a line range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer"},
                    "end_line": {"type": "integer"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace a single unique occurrence of old_string with new_string in a file. Fails if old_string is not unique.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_string": {"type": "string"},
                    "new_string": {"type": "string"},
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file at path (relative to working directory).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in a directory (non-recursive).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Signal that you are done making edits. Call this to exit the loop.",
            "parameters": {
                "type": "object",
                "properties": {"summary": {"type": "string"}},
                "required": ["summary"],
            },
        },
    },
]


def execute_tool(workdir: Path, name: str, args: dict) -> str:
    """Tool implementations matching pilot_driftbench_agent_gemini.py's Toolbox semantics."""
    try:
        wd = workdir.resolve()
        def _resolve(rel: str) -> Path:
            p = (wd / rel).resolve()
            if not str(p).startswith(str(wd)):
                raise ValueError(f"path escapes workdir: {rel}")
            return p

        if name == "shell":
            try:
                proc = subprocess.run(
                    ["bash", "-c", args["command"]],
                    cwd=str(wd), capture_output=True, text=True, timeout=60,
                )
                out = proc.stdout[-20_000:] if proc.stdout else ""
                err = proc.stderr[-5_000:] if proc.stderr else ""
                return json.dumps({"stdout": out, "stderr": err, "exit_code": proc.returncode})
            except subprocess.TimeoutExpired:
                return json.dumps({"stdout": "", "stderr": "timeout after 60s", "exit_code": -1})

        if name == "read_file":
            p = _resolve(args["path"])
            if not p.exists():
                return json.dumps({"error": f"not found: {args['path']}"})
            lines = p.read_text(errors="replace").splitlines()
            start_line = args.get("start_line"); end_line = args.get("end_line")
            if start_line is not None or end_line is not None:
                s = max(0, (start_line or 1) - 1)
                e = end_line if end_line is not None else len(lines)
                lines = lines[s:e]
            content = "\n".join(lines)
            if len(content) > 40_000:
                content = content[:40_000] + "\n... [truncated]"
            return json.dumps({"content": content, "lines": len(lines)})

        if name == "edit_file":
            p = _resolve(args["path"])
            if not p.exists():
                return json.dumps({"error": f"not found: {args['path']}"})
            src = p.read_text()
            count = src.count(args["old_string"])
            if count == 0:
                return json.dumps({"error": "old_string not found"})
            if count > 1:
                return json.dumps({"error": f"old_string matches {count} times; narrow it"})
            p.write_text(src.replace(args["old_string"], args["new_string"], 1))
            return json.dumps({"ok": True, "path": str(p.relative_to(wd))})

        if name == "write_file":
            p = _resolve(args["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"])
            return json.dumps({"ok": True, "bytes": len(args["content"])})

        if name == "list_files":
            p = _resolve(args.get("path", "."))
            if not p.is_dir():
                return json.dumps({"error": f"not a directory: {args.get('path', '.')}"})
            entries = [{"name": c.name, "is_dir": c.is_dir()} for c in sorted(p.iterdir())]
            return json.dumps({"entries": entries})

        if name == "finish":
            return json.dumps({"ok": True, "summary": args.get("summary", "")[:200]})
    except Exception as exc:
        return json.dumps({"error": str(exc)})
    return json.dumps({"error": f"unknown tool {name}"})


def invoke_gemini_or_agent(workdir: Path, prompt: str) -> tuple[dict, str]:
    """Run a DeepSeek model via OpenRouter as an agent in workdir."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    history = [{"role": "user", "content": prompt}]
    tool_calls_total = 0
    tool_call_counts: dict[str, int] = {}
    total_input = total_output = total_cached = 0
    iterations = 0
    is_error = False
    stop_reason = ""
    raw_events: list[dict] = []
    t0 = time.time()

    while iterations < MAX_TURNS:
        iterations += 1
        last_err = None
        completion = None
        for attempt in range(4):
            try:
                completion = client.chat.completions.create(
                    model=MODEL_ID,
                    messages=history,
                    tools=TOOLS,
                    tool_choice="auto",
                    timeout=180,
                )
                break
            except (RateLimitError, APIError) as exc:
                last_err = exc
                wait = 2 ** attempt
                logger.warning("gemini iter %d attempt %d: %s; retry in %ds",
                               iterations, attempt, exc, wait)
                time.sleep(wait)
        if completion is None:
            logger.error("gemini call failed iter %d: %s", iterations, last_err)
            is_error = True
            stop_reason = f"api_failed: {last_err}"
            break

        msg = completion.choices[0].message
        usage = completion.usage
        if usage is not None:
            total_input += usage.prompt_tokens or 0
            total_output += usage.completion_tokens or 0
            cached = getattr(usage, "prompt_tokens_details", None)
            if cached and getattr(cached, "cached_tokens", None):
                total_cached += cached.cached_tokens
        raw_events.append(completion.model_dump())

        if not msg.tool_calls:
            stop_reason = "no_tool_calls"
            break

        history.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
        })

        stop_signaled = False
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls_total += 1
            tool_call_counts[name] = tool_call_counts.get(name, 0) + 1
            output = execute_tool(workdir, name, args)
            history.append({
                "role": "tool", "tool_call_id": tc.id,
                "name": name, "content": output,
            })
            if name == "finish":
                stop_signaled = True

        if stop_signaled:
            stop_reason = "finish_tool"
            break

    duration_ms = int((time.time() - t0) * 1000)
    metrics = {
        "input_tokens": total_input,
        "output_tokens": total_output,
        "cache_creation_tokens": 0,
        "cache_read_tokens": total_cached,
        "cost_usd": 0.0,  # OpenRouter does not return cost; computed downstream from api_pricing
        "num_turns": iterations,
        "tool_calls_total": tool_calls_total,
        "tool_call_counts": tool_call_counts,
        "duration_ms": duration_ms,
        "session_id": "",
        "stop_reason": stop_reason,
        "terminal_reason": "",
        "is_error": is_error,
    }
    return metrics, json.dumps(raw_events)


def diff_v2(workdir: Path) -> str:
    proc = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "diff", "--no-color", "HEAD", "--", "v2/"],
        cwd=str(workdir), capture_output=True, text=True,
    )
    return proc.stdout


def run_trial() -> dict:
    logger.info("=" * 60)
    logger.info("DriftBench QWEN AGENT TRIAL: %s, model=%s, model_id=%s, trial=%s",
                CONDITION, MODEL, MODEL_ID, TRIAL or "(none)")
    logger.info("=" * 60)

    baseline_deltas = collect_deltas(f"http://localhost:{V1_PORT}", f"http://localhost:{REFERENCE_PORT}")
    baseline_active = active_bugs(baseline_deltas)
    baseline_multi = active_multi_sites(baseline_deltas)
    logger.info("Baseline single-site bugs: %d/%d", len(baseline_active), len(SIGNATURES))

    deltas_report = format_text_report(baseline_deltas) if CONDITION == "treatment" else None

    with tempfile.TemporaryDirectory(prefix="sarb_gemini_or_") as tmp:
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
        (workdir / "_prompt.txt").write_text(prompt)
        metrics, raw_json = invoke_gemini_or_agent(workdir, prompt)

        raw_file = RESULTS_DIR / f"driftbench_agent_gemini_openrouter_{MODEL}_{CONDITION}{TRIAL_SUFFIX}_raw.json"
        raw_file.write_text(raw_json)

        diff = diff_v2(workdir)
        patch_file = RESULTS_DIR / f"driftbench_agent_gemini_openrouter_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.patch"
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
    multi_fully_fixed = sum(1 for s in multi_scores.values() if s["fully_fixed"])
    multi_sites_fixed_total = sum(s["fixed_count"] for s in multi_scores.values())
    multi_sites_baseline_total = sum(len(s["sites_baseline_active"]) for s in multi_scores.values())

    logger.info("Patch applied: %s syntax_valid: %s", patch_ok, patch_syntax_valid)
    if patch_error:
        logger.info("Patch error: %s", patch_error[:200])
    logger.info("Single-site bugs fixed: %d/%d", len(fixed), len(baseline_active))
    logger.info("Multi-site fully-fixed: %d/%d (sites: %d/%d)",
                multi_fully_fixed, len(multi_scores),
                multi_sites_fixed_total, multi_sites_baseline_total)
    logger.info("Agent metrics: turns=%d, in=%d, out=%d, duration=%ds",
                metrics["num_turns"], metrics["input_tokens"], metrics["output_tokens"],
                metrics["duration_ms"] // 1000)

    trial_data = {
        "condition": CONDITION,
        "model": MODEL,
        "model_id": MODEL_ID,
        "benchmark": "sarb-xxxl-agent-gemini-openrouter",
        "provider": PROVIDER,
        "max_turns": MAX_TURNS,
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
        "multi_site_fully_fixed_count": multi_fully_fixed,
        "multi_site_sites_fixed_total": multi_sites_fixed_total,
        "multi_site_sites_baseline_total": multi_sites_baseline_total,
        **metrics,
    }

    result_file = RESULTS_DIR / f"driftbench_agent_gemini_openrouter_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.json"
    result_file.write_text(json.dumps(trial_data, indent=2))
    logger.info("Saved: %s", result_file)
    return trial_data


if __name__ == "__main__":
    run_trial()
