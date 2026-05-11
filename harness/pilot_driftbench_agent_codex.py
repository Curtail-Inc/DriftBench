# ABOUTME: Agent-mode DriftBench fix-measurement.
# ABOUTME: Invokes claude CLI as an agent in a padded v1+v2 working tree, scores the resulting diff.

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
logger = logging.getLogger("driftbench_agent")

REPO_ROOT = Path(__file__).parent.parent.resolve()
SARB_DIR = REPO_ROOT
VENV_PYTHON = str(REPO_ROOT / ".venv" / "bin" / "python3")

MODEL = os.environ.get("PILOT_MODEL", "gpt-5.4")
TRIAL = os.environ.get("PILOT_TRIAL", "").strip()
TRIAL_SUFFIX = f"_trial{TRIAL}" if TRIAL else ""
MAX_TURNS = int(os.environ.get("PILOT_MAX_TURNS", "150"))
BLIND = os.environ.get("PILOT_BLIND", "0").strip() == "1"
PROVIDER = "openai"

# v5.3 length-matched ablation. ARM in {control, ncast, random_tokens, source_padding}.
# When unset, falls back to PILOT_CONDITION (control/treatment) for v5.0/v5.1/v5.2 compat.
_ARM_ENV = os.environ.get("PILOT_ARM", "").strip()
_VALID_ARMS = {"control", "ncast", "random_tokens", "source_padding"}
if _ARM_ENV and _ARM_ENV not in _VALID_ARMS:
    raise SystemExit(f"PILOT_ARM={_ARM_ENV!r} not in {sorted(_VALID_ARMS)}")
ARM = _ARM_ENV
CONDITION = ARM if ARM else os.environ.get("PILOT_CONDITION", "treatment").strip()

if ARM:
    _RESULTS_SUBDIR = "driftbench_agent_ablation_codex_blind" if BLIND else "driftbench_agent_ablation_codex"
    _FILENAME_PREFIX = "driftbench_agent_ablation_codex"
    _FILENAME_COND = ARM
else:
    _RESULTS_SUBDIR = "driftbench_agent_codex_blind" if BLIND else "driftbench_agent_codex"
    _FILENAME_PREFIX = "driftbench_agent_codex"
    _FILENAME_COND = CONDITION

RESULTS_DIR = REPO_ROOT / "results" / "pilot" / _RESULTS_SUBDIR
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

V1_PORT = 7800
REFERENCE_PORT = 7801
PATCHED_PORT = int(os.environ.get("PILOT_PATCHED_PORT", "7803"))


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
    """Construct the agent prompt. ``deltas_report`` is non-None for treatment."""
    if BLIND:
        base = """You are auditing a Flask-based TaskBoard API for behavioral regressions before deployment.

The working directory contains one directory:
- `v2/` -- the version about to ship. YOU WILL MODIFY THESE FILES to fix bugs.

The functional test suite passes. Tests check status codes and required-field presence, but NOT types, formats, Unicode normalization, sort order, response headers, or error-envelope shape. A previous version of this API existed (v1) and set the canonical observable behavior; users of this service rely on that behavior continuing. Your job is to review v2/ and restore any observable behavior that v2/ departs from what a well-behaved API of this shape would produce.

Use bash (rg, ls, cat, sed) and apply_patch to navigate and modify v2/. The codebase is large (~300k lines including v2/extensions/). Bugs live in these eight files:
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

Use any tools you need (Read, Grep, Glob, Bash) to navigate the codebase. You may read both `v1/` and `v2/` freely. Use `Edit` to modify files in `v2/`. Do NOT modify `v1/` -- it is the reference.

The codebase is large (~300k lines including auxiliary modules in v2/extensions/). The actual bugs live in these eight files under v2/:
  app.py, middleware.py, policies.py, serializers.py,
  validators.py, permissions.py, reports.py, data.py

When you are satisfied that v2/ matches v1/'s observable behavior, STOP. Do not verify by running tests. Do not explain your changes. Just make the edits and exit.
"""
    if deltas_report:
        base += "\n\n## ReGrade behavioral delta report (pre-computed by replaying v1 traffic against v2)\n\n"
        base += deltas_report
    return base


def invoke_codex_agent(workdir: Path, prompt: str) -> tuple[dict, str]:
    """Run codex as an agent in workdir. Return (metrics dict, raw_ndjson_text)."""
    cmd = [
        "codex", "exec", "--json",
        "--dangerously-bypass-approvals-and-sandbox",
        "-m", MODEL,
        "-C", str(workdir),
    ]
    logger.info("Invoking codex agent in %s (model=%s)", workdir, MODEL)
    t0 = time.time()
    result = subprocess.run(
        cmd, cwd=str(workdir), input=prompt,
        capture_output=True, text=True, timeout=1800,
    )
    duration_ms = int((time.time() - t0) * 1000)
    if result.returncode != 0:
        logger.warning("codex returned rc=%d, stderr=%r", result.returncode, result.stderr[:500])

    # codex exec --json emits newline-delimited JSON events to stdout.
    events = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass

    # Aggregate usage across all turn.completed events.
    total_input = total_cached = total_output = 0
    num_turns = 0
    for e in events:
        if e.get("type") == "turn.started":
            num_turns += 1
        elif e.get("type") == "turn.completed":
            usage = e.get("usage", {}) or {}
            total_input += usage.get("input_tokens", 0)
            total_cached += usage.get("cached_input_tokens", 0)
            total_output += usage.get("output_tokens", 0)

    # Count tool invocations: command_execution + file_change items.
    tool_call_counts: dict[str, int] = {}
    tool_calls = 0
    for e in events:
        if e.get("type") not in ("item.completed", "item.started"):
            continue
        if e.get("type") == "item.started":
            item = e.get("item", {}) or {}
            t = item.get("type", "")
            if t in ("command_execution", "file_change"):
                tool_calls += 1
                tool_call_counts[t] = tool_call_counts.get(t, 0) + 1

    thread_id = ""
    is_error = False
    for e in events:
        if e.get("type") == "thread.started":
            thread_id = e.get("thread_id", "")
        elif e.get("type") == "turn.failed":
            is_error = True

    metrics = {
        "input_tokens": total_input,
        "output_tokens": total_output,
        "cache_creation_tokens": 0,
        "cache_read_tokens": total_cached,
        "cost_usd": 0.0,  # codex exec doesn't report cost
        "num_turns": num_turns,
        "tool_calls_total": tool_calls,
        "tool_call_counts": tool_call_counts,
        "duration_ms": duration_ms,
        "session_id": thread_id,
        "stop_reason": "",
        "terminal_reason": "",
        "is_error": is_error,
    }
    return metrics, result.stdout


def diff_v2(workdir: Path) -> str:
    """After agent edits, produce unified diff of v2/ changes via git."""
    proc = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "diff", "--no-color", "HEAD", "--", "v2/"],
        cwd=str(workdir), capture_output=True, text=True,
    )
    return proc.stdout


def _prepare_payload(baseline_deltas) -> str | None:
    """Resolve the prompt payload based on ARM (or legacy CONDITION)."""
    if ARM:
        if ARM == "control":
            return None
        if ARM == "ncast":
            return format_text_report(baseline_deltas)
        sys.path.insert(0, str(REPO_ROOT))
        from tools.generate_ablation_payloads import generate_random_tokens, generate_source_padding  # noqa: E402
        trial_n = int(TRIAL) if TRIAL.isdigit() else 0
        if ARM == "random_tokens":
            return generate_random_tokens(MODEL, ARM, trial_n)
        if ARM == "source_padding":
            return generate_source_padding(MODEL, ARM, trial_n)
        raise SystemExit(f"unreachable: ARM={ARM}")
    return format_text_report(baseline_deltas) if CONDITION == "treatment" else None


def run_trial() -> dict:
    logger.info("=" * 60)
    arm_or_cond = ARM or CONDITION
    logger.info("DriftBench AGENT TRIAL: %s, model=%s, trial=%s", arm_or_cond, MODEL, TRIAL or "(none)")
    logger.info("=" * 60)

    # Baseline: which bugs are active in unpatched v2
    baseline_deltas = collect_deltas(f"http://localhost:{V1_PORT}", f"http://localhost:{REFERENCE_PORT}")
    baseline_active = active_bugs(baseline_deltas)
    baseline_multi = active_multi_sites(baseline_deltas)
    logger.info("Baseline single-site bugs: %d/%d", len(baseline_active), len(SIGNATURES))
    logger.info("Baseline multi-site bugs: %s",
                {k: len(v) for k, v in baseline_multi.items()})

    # Prepare deltas report for treatment condition only
    deltas_report = _prepare_payload(baseline_deltas)

    # Build working directory: copy v1+v2 (with padding) into a fresh git repo
    with tempfile.TemporaryDirectory(prefix="sarb_agent_") as tmp:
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
        # Count working-tree size so we know the padding is there
        line_count = sum(1 for f in (workdir / "v2").rglob("*.py")
                         for _ in f.read_text(errors="replace").splitlines())
        logger.info("Working tree v2 Python lines: %d", line_count)

        prompt = build_prompt(deltas_report)
        (workdir / "_prompt.txt").write_text(prompt)
        metrics, raw_json = invoke_codex_agent(workdir, prompt)

        # Capture raw output for audit
        raw_file = RESULTS_DIR / f"{_FILENAME_PREFIX}_{MODEL}_{_FILENAME_COND}{TRIAL_SUFFIX}_raw.json"
        raw_file.write_text(raw_json)

        # Extract diff from v2/ changes
        diff = diff_v2(workdir)
        patch_file = RESULTS_DIR / f"{_FILENAME_PREFIX}_{MODEL}_{_FILENAME_COND}{TRIAL_SUFFIX}.patch"
        patch_file.write_text(diff)
        logger.info("Agent produced %d lines of diff", len(diff.splitlines()))

        # Score: syntax-check v2, start patched server, replay, classify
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
    logger.info("Agent metrics: turns=%d, in=%d, out=%d, cache=%d, cost=$%.4f, duration=%ds",
                metrics["num_turns"], metrics["input_tokens"], metrics["output_tokens"],
                metrics["cache_read_tokens"], metrics["cost_usd"], metrics["duration_ms"] // 1000)

    trial_data = {
        "condition": CONDITION,
        "arm": ARM if ARM else None,
        "model": MODEL,
        "benchmark": "driftbench-agent-codex" + ("-ablation" if ARM else ""),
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

    result_file = RESULTS_DIR / f"{_FILENAME_PREFIX}_{MODEL}_{_FILENAME_COND}{TRIAL_SUFFIX}.json"
    result_file.write_text(json.dumps(trial_data, indent=2))
    logger.info("Saved: %s", result_file)
    return trial_data


if __name__ == "__main__":
    run_trial()
