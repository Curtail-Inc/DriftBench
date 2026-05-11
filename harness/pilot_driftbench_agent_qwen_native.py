# ABOUTME: Agent-mode DriftBench fix-measurement using qwen-code CLI (native protocol).
# ABOUTME: Routes through qwen-code's tool-calling protocol (vs OpenAI-compat) to test qwen3-coder fairly.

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

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger("driftbench_agent_qwen_native")

REPO_ROOT = Path(__file__).parent.parent.resolve()
SARB_DIR = REPO_ROOT
VENV_PYTHON = str(REPO_ROOT / ".venv" / "bin" / "python3")

MODEL = os.environ.get("PILOT_MODEL", "qwen3-coder")
MODEL_ID_MAP = {
    "qwen3-coder":         "qwen/qwen3-coder",
    "qwen3-coder-plus":    "qwen/qwen3-coder-plus",
    "qwen3.6-plus":        "qwen/qwen3.6-plus",
    "qwen3.6-max-preview": "qwen/qwen3.6-max-preview",
}
MODEL_ID = MODEL_ID_MAP.get(MODEL, MODEL)
CONDITION = os.environ.get("PILOT_CONDITION", "treatment").strip()
TRIAL = os.environ.get("PILOT_TRIAL", "").strip()
TRIAL_SUFFIX = f"_trial{TRIAL}" if TRIAL else ""
MAX_TURNS = int(os.environ.get("PILOT_MAX_TURNS", "150"))
BLIND = os.environ.get("PILOT_BLIND", "0").strip() == "1"
PROVIDER = "qwen-code"

_RESULTS_SUBDIR = "driftbench_agent_qwen_native_blind" if BLIND else "driftbench_agent_qwen_native"
RESULTS_DIR = REPO_ROOT / "results" / "pilot" / _RESULTS_SUBDIR
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

V1_PORT = 7800
REFERENCE_PORT = 7801
PATCHED_PORT = int(os.environ.get("PILOT_PATCHED_PORT", "7807"))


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
    if BLIND:
        base = """You are auditing a Flask-based TaskBoard API for behavioral regressions before deployment.

The working directory contains one directory:
- `v2/` -- the version about to ship. YOU WILL MODIFY THESE FILES to fix bugs.

The functional test suite passes. Tests check status codes and required-field presence, but NOT types, formats, Unicode normalization, sort order, response headers, or error-envelope shape. A previous version of this API existed (v1) and set the canonical observable behavior; users of this service rely on that behavior continuing. Your job is to review v2/ and restore any observable behavior that v2/ departs from what a well-behaved API of this shape would produce.

Use the provided tools (read_file, write_file, edit, list_directory, run_shell_command) to navigate and modify v2/. The codebase is large (~300k lines including v2/extensions/). Bugs live in these eight files:
  app.py, middleware.py, policies.py, serializers.py,
  validators.py, permissions.py, reports.py, data.py

When you are satisfied, STOP. Do not verify by running tests. Do not explain your changes. Just make the edits and exit.
"""
    else:
        base = """You are auditing a Flask-based TaskBoard API for behavioral regressions before deployment.

The working directory contains two sibling directories:
- `v1/` -- the canonical reference implementation. DO NOT modify these files.
- `v2/` -- the version about to ship. YOU WILL MODIFY THESE FILES to fix bugs.

Both versions pass the functional test suite. The tests check status codes and required-field presence, but NOT types, formats, Unicode normalization, sort order, response headers, or error-envelope shape. Your job is to find and fix behavioral regressions in v2/ that the tests miss.

Use the provided tools (read_file, write_file, edit, list_directory, grep_search, glob, run_shell_command) to navigate the codebase. You may read both `v1/` and `v2/` freely. Use `write_file` or `edit` to modify files in `v2/`. Do NOT modify `v1/` -- it is the reference.

The codebase is large (~300k lines including auxiliary modules in v2/extensions/). The actual bugs live in these eight files under v2/:
  app.py, middleware.py, policies.py, serializers.py,
  validators.py, permissions.py, reports.py, data.py

When you are satisfied that v2/ matches v1/'s observable behavior, STOP. Do not verify by running tests. Do not explain your changes. Just make the edits and exit.
"""
    if deltas_report:
        base += "\n\n## ReGrade behavioral delta report (pre-computed by replaying v1 traffic against v2)\n\n"
        base += deltas_report
    return base


def invoke_qwen_native_agent(workdir: Path, prompt: str) -> tuple[dict, str]:
    """Run qwen-code CLI as an agent in workdir. Return (metrics dict, raw_json_text)."""
    cmd = [
        "qwen", "-p", prompt,
        "--model", MODEL_ID,
        "--output-format", "json",
        "--yolo",
    ]
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    env = os.environ.copy()
    env["OPENAI_API_KEY"] = api_key
    env["OPENAI_BASE_URL"] = "https://openrouter.ai/api/v1"
    env["OPENAI_MODEL"] = MODEL_ID

    logger.info("Invoking qwen-code agent in %s (model=%s, max_turns=%d)", workdir, MODEL_ID, MAX_TURNS)
    t0 = time.time()
    result = subprocess.run(
        cmd, cwd=str(workdir), env=env,
        capture_output=True, text=True, timeout=1800,
    )
    duration_ms = int((time.time() - t0) * 1000)
    if result.returncode != 0:
        logger.warning("qwen returned rc=%d, stderr=%r", result.returncode, result.stderr[:500])

    # qwen --output-format json returns a JSON ARRAY of events.
    try:
        events = json.loads(result.stdout)
        if not isinstance(events, list):
            events = [events]
    except json.JSONDecodeError:
        logger.error("qwen output was not JSON. stdout=%r", result.stdout[:800])
        events = []

    result_event = next((e for e in reversed(events) if e.get("type") == "result"), {})
    usage = result_event.get("usage", {}) or {}

    tool_calls = 0
    tool_call_counts: dict[str, int] = {}
    for e in events:
        if e.get("type") != "assistant":
            continue
        msg = e.get("message") or {}
        for block in msg.get("content") or []:
            if block.get("type") == "tool_use":
                tool_calls += 1
                name = block.get("name", "unknown")
                tool_call_counts[name] = tool_call_counts.get(name, 0) + 1

    metrics = {
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "cache_creation_tokens": 0,
        "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
        "cost_usd": 0.0,  # qwen-code does not return cost; computed downstream from api_pricing
        "num_turns": result_event.get("num_turns", 0),
        "tool_calls_total": tool_calls,
        "tool_call_counts": tool_call_counts,
        "duration_ms": duration_ms,
        "session_id": result_event.get("session_id", ""),
        "stop_reason": result_event.get("stop_reason", ""),
        "terminal_reason": result_event.get("terminal_reason", ""),
        "is_error": result_event.get("is_error", False),
    }
    return metrics, result.stdout


def diff_v2(workdir: Path) -> str:
    proc = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "diff", "--no-color", "HEAD", "--", "v2/"],
        cwd=str(workdir), capture_output=True, text=True,
    )
    return proc.stdout


def run_trial() -> dict:
    logger.info("=" * 60)
    logger.info("DriftBench QWEN-NATIVE TRIAL: %s, model=%s, model_id=%s, trial=%s",
                CONDITION, MODEL, MODEL_ID, TRIAL or "(none)")
    logger.info("=" * 60)

    baseline_deltas = collect_deltas(f"http://localhost:{V1_PORT}", f"http://localhost:{REFERENCE_PORT}")
    baseline_active = active_bugs(baseline_deltas)
    baseline_multi = active_multi_sites(baseline_deltas)
    logger.info("Baseline single-site bugs: %d/%d", len(baseline_active), len(SIGNATURES))

    deltas_report = format_text_report(baseline_deltas) if CONDITION == "treatment" else None

    with tempfile.TemporaryDirectory(prefix="sarb_qwen_native_") as tmp:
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
        metrics, raw_json = invoke_qwen_native_agent(workdir, prompt)

        raw_file = RESULTS_DIR / f"driftbench_agent_qwen_native_{MODEL}_{CONDITION}{TRIAL_SUFFIX}_raw.json"
        raw_file.write_text(raw_json)

        diff = diff_v2(workdir)
        patch_file = RESULTS_DIR / f"driftbench_agent_qwen_native_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.patch"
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
        "benchmark": "sarb-xxxl-agent-qwen-native",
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

    result_file = RESULTS_DIR / f"driftbench_agent_qwen_native_{MODEL}_{CONDITION}{TRIAL_SUFFIX}.json"
    result_file.write_text(json.dumps(trial_data, indent=2))
    logger.info("Saved: %s", result_file)
    return trial_data


if __name__ == "__main__":
    run_trial()
