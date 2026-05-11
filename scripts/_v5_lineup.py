"""ABOUTME: Shared constants and canonical trial loader for v5 paper analyses.
ABOUTME: Used by regenerate_figures.py and the three v5.1 supplementary scripts."""

import json
import re
from collections import namedtuple
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

CURTAIL_RED = "#D41920"
CURTAIL_GREY = "#888888"
CURTAIL_GREEN = "#0a7a2c"
CURTAIL_CHARCOAL = "#1a1a1a"

RESULTS_DIRS = [
    REPO / "results/pilot/driftbench_agent_blind",
    REPO / "results/pilot/driftbench_agent_codex_blind",
    REPO / "results/pilot/driftbench_agent_gemini_blind",
    REPO / "results/pilot/driftbench_agent_grok_blind",
    REPO / "results/pilot/driftbench_agent_qwen_blind",
    REPO / "results/pilot/driftbench_agent_qwen_native_blind",
    REPO / "results/pilot/driftbench_agent_deepseek_blind",
]

# (display_label, provider, model_alias_in_data)
LINEUP = [
    ("Haiku 4.5", "anthropic", "haiku"),
    ("Sonnet 4.6", "anthropic", "sonnet"),
    ("Opus 4.7", "anthropic", "opus"),
    ("Opus 4.6", "anthropic", "claude-opus-4-6"),
    ("GPT-5.4", "openai", "gpt-5.4"),
    ("GPT-5.5", "openai", "gpt-5.5"),
    ("Gemini 3 FP", "gemini", "gemini-3-flash-preview"),
    ("Gemini 3.1 PP", "gemini", "gemini-3.1-pro-preview"),
    ("Grok 3 Mini", "grok", "grok-3-mini"),
    ("Grok 3 Fast", "grok", "grok-3-fast"),
    ("Grok 4.20 R", "grok", "grok-4.20-0309-reasoning"),
    ("Qwen3.6-Plus", "openrouter-qwen", "qwen3.6-plus"),
    ("Qwen3.6-Max-Preview", "openrouter-qwen", "qwen3.6-max-preview"),
    ("Qwen3-Coder-Plus", "qwen-code", "qwen3-coder-plus"),
    ("Qwen3-Coder", "qwen-code", "qwen3-coder"),
    ("DeepSeek V4 Pro", "openrouter-deepseek", "deepseek-v4-pro"),
    ("DeepSeek V4 Flash", "openrouter-deepseek", "deepseek-v4-flash"),
]

CANONICAL_BUGS = [
    "audit_target_lowercase", "cache_control", "cors_wildcard",
    "decimal_float", "error_shape", "large_int", "null_shift",
    "ordering_shift", "precision_shift", "ratelimit_drop",
    "search_case_sensitive", "shape_shift", "truncate_ellipsis",
    "type_shift", "unicode_norm", "unread_filter_broadening",
    "webhook_events_sort", "whitespace_strip",
]

TrialRecord = namedtuple(
    "TrialRecord",
    ["model", "condition", "trial_n", "fixed_bugs", "fixed_count", "source_path"],
)


def _model_aliases():
    return {alias for _, _, alias in LINEUP}


def _lineup_pairs():
    """Return set of (provider, model_alias) pairs from LINEUP."""
    return {(provider, alias) for _, provider, alias in LINEUP}


def _parse_trial_filename(name):
    """Return (condition, trial_n) for a canonical filename, or None."""
    m = re.search(r"_(control|treatment)_trial([1-4])\.json$", name)
    if not m:
        return None
    return m.group(1), int(m.group(2))


def load_trials(extra_dirs=None, strict_dir_check=True):
    """Load all canonical trial records from RESULTS_DIRS (+ extra_dirs).

    Validates each JSON's baseline_active_bugs against CANONICAL_BUGS; raises
    ValueError on mismatch. Three classes of records are silently skipped:
    (1) files whose names don't match the canonical filename pattern (excludes
    _raw.json, smoke, and re-run files); (2) records whose `model` is not in
    LINEUP; (3) records whose `(provider, model)` pair doesn't match a LINEUP
    entry — this disambiguates aliases like `qwen3-coder` that exist under
    both `openrouter-qwen` and `qwen-code` providers. Returns a list of
    TrialRecord.
    """
    canonical_set = set(CANONICAL_BUGS)
    aliases = _model_aliases()
    pairs = _lineup_pairs()
    dirs = list(RESULTS_DIRS) + (list(extra_dirs) if extra_dirs else [])
    records = []
    for d in dirs:
        if not d.is_dir():
            if strict_dir_check:
                raise FileNotFoundError(f"results dir not found: {d}")
            continue
        for path in sorted(d.iterdir()):
            if not path.is_file():
                continue
            parsed = _parse_trial_filename(path.name)
            if parsed is None:
                continue
            condition, trial_n = parsed
            try:
                data = json.loads(path.read_text())
            except json.JSONDecodeError as e:
                raise ValueError(f"unreadable JSON at {path}: {e}") from e
            if not isinstance(data, dict):
                raise ValueError(f"non-object JSON at {path}")
            model = data.get("model", "")
            if model not in aliases:
                # Not a v5 lineup model; skip silently (e.g., experimental cells).
                continue
            provider = data.get("provider", "")
            if provider and (provider, model) not in pairs:
                # Same alias recorded under a different provider than LINEUP
                # specifies (e.g. qwen3-coder via openrouter-qwen when LINEUP
                # entry is qwen-code) — skip silently.
                continue
            baseline = set(data.get("baseline_active_bugs", []))
            if baseline != canonical_set:
                diff = baseline.symmetric_difference(canonical_set)
                raise ValueError(
                    f"non-canonical baseline_active_bugs at {path}: "
                    f"symmetric difference = {sorted(diff)}"
                )
            fixed_bugs = set(data.get("fixed_bugs", []))
            fixed_count = data.get("fixed_count", 0)
            if data.get("condition") != condition:
                raise ValueError(
                    f"condition mismatch at {path}: filename says {condition}, "
                    f"JSON says {data.get('condition')}"
                )
            records.append(TrialRecord(
                model=model,
                condition=condition,
                trial_n=trial_n,
                fixed_bugs=fixed_bugs,
                fixed_count=fixed_count,
                source_path=path,
            ))
    return records
