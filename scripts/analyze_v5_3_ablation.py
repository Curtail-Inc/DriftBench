"""ABOUTME: v5.3 length-matched ablation analyzer.
ABOUTME: Implements the analysis plan pre-registered at docs/paper_v5/preregistration_2026-05-05_length_matched_ablation.md.

Usage:
    .venv/bin/python3 analyze_v5_3_ablation.py            # full report
    .venv/bin/python3 analyze_v5_3_ablation.py --partial  # summary even with incomplete data
    .venv/bin/python3 analyze_v5_3_ablation.py --csv out.csv --md out.md --heatmap out.png

Outputs:
    - stdout: human-readable summary table per (cell, arm) + H1/H2/H3 Wilcoxon
    - --csv: per-trial flat CSV
    - --md: markdown table fragment for paper supplement
    - --heatmap: 18 bugs × 12 (cell, arm) heatmap PNG (requires matplotlib)
"""

import argparse
import csv
import glob
import json
import os
import statistics
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
ANTHROPIC_DIR = REPO_ROOT / "results" / "pilot" / "driftbench_agent_ablation_blind"
OPENAI_DIR = REPO_ROOT / "results" / "pilot" / "driftbench_agent_ablation_codex_blind"
RESULTS_DIRS = [
    (ANTHROPIC_DIR, "driftbench_agent_ablation_"),
    (OPENAI_DIR,    "driftbench_agent_ablation_codex_"),
]
RESULTS_DIR = ANTHROPIC_DIR  # legacy alias for callers passing --results-dir
PREREG_PATH = REPO_ROOT / "docs" / "paper_v5" / "preregistration_2026-05-05_length_matched_ablation.md"

CELLS = ["haiku", "sonnet", "opus", "gpt-5.4", "gpt-5.5"]
ARMS = ["control", "ncast", "random_tokens", "source_padding"]
N_TARGET = 10  # baseline n; expand to 20 per pre-reg §3.3 if inconclusive


def load_trials(results_dir: Path | None = None) -> list[dict]:
    """Load all ablation trial JSONs from both Anthropic and OpenAI ablation dirs.

    If `results_dir` is passed, scan only that dir (legacy behavior, used by tests).
    Otherwise scan both ANTHROPIC_DIR and OPENAI_DIR.
    """
    if results_dir is not None:
        scan_specs = [(results_dir, "driftbench_agent_ablation_")]
    else:
        scan_specs = RESULTS_DIRS

    trials = []
    for d, prefix in scan_specs:
        pattern = str(d / f"{prefix}*_trial*.json")
        for path in sorted(glob.glob(pattern)):
            if path.endswith("_raw.json"):
                continue
            try:
                data = json.load(open(path))
            except (json.JSONDecodeError, OSError) as e:
                print(f"  WARN: skipping {path}: {e}", file=sys.stderr)
                continue
            bn = os.path.basename(path)
            # Strip prefix and .json suffix; bn becomes "<cell>_<arm>_trial<N>"
            if not bn.startswith(prefix):
                continue
            stem = bn[len(prefix):-len(".json")]
            if "_trial" not in stem:
                continue
            head, _, trial_str = stem.rpartition("_trial")
            try:
                trial_n = int(trial_str)
            except ValueError:
                continue
            cell = arm = None
            for c in CELLS:
                for a in ARMS:
                    if head == f"{c}_{a}":
                        cell, arm = c, a
                        break
                if cell:
                    break
            if cell is None or arm is None:
                print(f"  WARN: could not parse cell/arm from {bn}", file=sys.stderr)
                continue
            trials.append({
                "cell": cell,
                "arm": arm,
                "trial": trial_n,
                "fixed_count": data.get("fixed_count", 0),
                "fixed_bugs": data.get("fixed_bugs", []),
                "patch_applied": data.get("patch_applied", False),
                "patch_syntax_valid": data.get("patch_syntax_valid", False),
                "duration_ms": data.get("duration_ms", 0),
                "cost_usd": data.get("cost_usd", 0.0),
                "raw_path": path,
            })
    return trials


def aggregate(trials: list[dict]) -> dict[tuple[str, str], dict]:
    """Compute per-(cell, arm) summary stats."""
    by_cell_arm: dict[tuple[str, str], list[int]] = defaultdict(list)
    for t in trials:
        by_cell_arm[(t["cell"], t["arm"])].append(t["fixed_count"])
    out = {}
    for key, fixed_counts in by_cell_arm.items():
        n = len(fixed_counts)
        mean = statistics.mean(fixed_counts) if n else float("nan")
        sd = statistics.stdev(fixed_counts) if n >= 2 else 0.0
        out[key] = {"n": n, "mean": mean, "sd": sd, "fixed_counts": fixed_counts}
    return out


def paired_per_trial(trials: list[dict], arm_a: str, arm_b: str) -> tuple[list[int], list[int]]:
    """Build paired (a_counts, b_counts) lists across (cell, trial) where both arms exist."""
    by_key: dict[tuple[str, int], dict[str, int]] = defaultdict(dict)
    for t in trials:
        if t["arm"] in (arm_a, arm_b):
            by_key[(t["cell"], t["trial"])][t["arm"]] = t["fixed_count"]
    a_list, b_list = [], []
    for arms in by_key.values():
        if arm_a in arms and arm_b in arms:
            a_list.append(arms[arm_a])
            b_list.append(arms[arm_b])
    return a_list, b_list


def wilcoxon_paired(a: list[int], b: list[int]) -> dict:
    """Paired Wilcoxon signed-rank, two-sided, exact when n_effective ≤ 25."""
    if len(a) != len(b):
        raise ValueError("paired lists must align")
    n = len(a)
    diffs = [bi - ai for ai, bi in zip(a, b)]
    n_effective = sum(1 for d in diffs if d != 0)
    if n_effective == 0:
        return {"n": n, "n_effective": 0, "W": 0.0, "p_two_sided": 1.0,
                "mean_diff": 0.0, "median_diff": 0.0}
    try:
        from scipy.stats import wilcoxon
        method = "exact" if n_effective <= 25 else "approx"
        result = wilcoxon(b, a, alternative="two-sided",
                          zero_method="wilcox", method=method)
        return {
            "n": n, "n_effective": n_effective,
            "W": float(result.statistic),
            "p_two_sided": float(result.pvalue),
            "mean_diff": statistics.mean(diffs),
            "median_diff": statistics.median(diffs),
        }
    except ImportError:
        return {"n": n, "n_effective": n_effective, "W": float("nan"),
                "p_two_sided": float("nan"),
                "mean_diff": statistics.mean(diffs),
                "median_diff": statistics.median(diffs)}


def bootstrap_ci(diffs, n_resamples: int = 10_000, alpha: float = 0.05) -> tuple[float, float]:
    """95% bootstrap CI on the mean of paired diffs (per pre-reg §5.1)."""
    if not diffs:
        return (float("nan"), float("nan"))
    import random
    rng = random.Random(20260505)  # deterministic for reproducibility
    n = len(diffs)
    means = []
    for _ in range(n_resamples):
        sample = [diffs[rng.randint(0, n - 1)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo_idx = int(n_resamples * alpha / 2)
    hi_idx = int(n_resamples * (1 - alpha / 2))
    return (means[lo_idx], means[hi_idx])


def holm_bonferroni(p_values: list[float], alpha: float = 0.05) -> list[bool]:
    """Holm-Bonferroni step-down. Returns reject-or-not list aligned to input order."""
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    m = len(p_values)
    decisions = [False] * m
    for rank, (orig_idx, p) in enumerate(indexed):
        threshold = alpha / (m - rank)
        if p <= threshold:
            decisions[orig_idx] = True
        else:
            break  # step-down: once we fail to reject, all larger p-values also fail
    return decisions


def print_per_cell_arm_table(agg: dict, file=sys.stdout):
    print("\n## Per-(cell, arm) summary", file=file)
    print(file=file)
    header = f"{'cell':<8}{'arm':<18}{'n':<5}{'mean':<8}{'sd':<8}{'min':<6}{'max':<6}"
    print(header, file=file)
    print("-" * len(header), file=file)
    for cell in CELLS:
        for arm in ARMS:
            row = agg.get((cell, arm))
            if row is None:
                print(f"{cell:<8}{arm:<18}{'0':<5}{'-':<8}{'-':<8}{'-':<6}{'-':<6}", file=file)
                continue
            counts = row["fixed_counts"]
            mn = min(counts) if counts else float("nan")
            mx = max(counts) if counts else float("nan")
            print(f"{cell:<8}{arm:<18}{row['n']:<5}{row['mean']:<8.2f}"
                  f"{row['sd']:<8.2f}{mn:<6}{mx:<6}", file=file)


def print_hypothesis_tests(trials: list[dict], file=sys.stdout):
    """H1 (B vs A), H2 (B vs C), H3 (B vs D) — paired Wilcoxon, Holm-Bonferroni."""
    pairs = [
        ("H1", "ncast", "control",        "B (NCAST) > A (control)"),
        ("H2", "ncast", "random_tokens",  "B (NCAST) > C (random tokens)"),
        ("H3", "ncast", "source_padding", "B (NCAST) > D (source padding)"),
    ]
    results = []
    for name, arm_b, arm_other, claim in pairs:
        b_list, other_list = paired_per_trial(trials, arm_b, arm_other)
        diffs = [b - o for b, o in zip(b_list, other_list)]
        wil = wilcoxon_paired(other_list, b_list)  # reverse-arg → diff = b - other matches mean_diff
        ci_lo, ci_hi = bootstrap_ci(diffs)
        results.append({
            "name": name, "claim": claim,
            "n_pairs": len(b_list),
            "mean_diff": wil["mean_diff"],
            "ci_lo": ci_lo, "ci_hi": ci_hi,
            "W": wil["W"], "p": wil["p_two_sided"],
        })

    p_values = [r["p"] for r in results]
    decisions = holm_bonferroni(p_values, alpha=0.05)

    print("\n## Pre-registered primary hypotheses (Wilcoxon paired, Holm-Bonferroni α=0.05 family-wise)", file=file)
    print(file=file)
    header = f"{'H':<4}{'claim':<42}{'n_pair':<8}{'meanΔ':<8}{'95% CI':<18}{'W':<8}{'p':<10}{'reject?':<8}"
    print(header, file=file)
    print("-" * len(header), file=file)
    for r, rej in zip(results, decisions):
        ci_str = f"[{r['ci_lo']:+.2f},{r['ci_hi']:+.2f}]"
        p_str = "<1e-4" if r["p"] < 1e-4 else f"{r['p']:.4f}"
        rej_str = "YES" if rej else "no"
        print(f"{r['name']:<4}{r['claim']:<42}{r['n_pairs']:<8}"
              f"{r['mean_diff']:<+8.2f}{ci_str:<18}{r['W']:<8.1f}{p_str:<10}{rej_str:<8}", file=file)
    return results, decisions


def print_h4_dose_response(agg: dict, file=sys.stdout):
    """H4: NCAST-vs-padding rescue scales with model capability."""
    print("\n## H4 (descriptive — no inferential test per pre-reg §5.1)", file=file)
    print(file=file)
    print(f"{'cell':<10}{'tier':<14}{'mean(B)−mean(D)':<18}", file=file)
    print("-" * 42, file=file)
    tiers = {
        "haiku": "Budget",
        "sonnet": "Frontier-mid",
        "opus": "Frontier",
        "gpt-5.4": "OpenAI baseline",
        "gpt-5.5": "OpenAI flagship",
    }
    for cell in CELLS:
        b = agg.get((cell, "ncast"))
        d = agg.get((cell, "source_padding"))
        if b is None or d is None:
            print(f"{cell:<10}{tiers[cell]:<14}{'(insufficient data)':<18}", file=file)
            continue
        delta = b["mean"] - d["mean"]
        print(f"{cell:<10}{tiers[cell]:<14}{delta:<+18.2f}", file=file)


def print_progress(trials: list[dict], file=sys.stdout):
    """Coverage table — useful while trials are still landing."""
    by_key: dict[tuple[str, str], int] = defaultdict(int)
    for t in trials:
        by_key[(t["cell"], t["arm"])] += 1
    print("\n## Progress (trials landed per cell × arm)", file=file)
    print(file=file)
    header = f"{'cell':<8}" + "".join(f"{a:<18}" for a in ARMS)
    print(header, file=file)
    print("-" * len(header), file=file)
    for cell in CELLS:
        row = f"{cell:<8}"
        for arm in ARMS:
            n = by_key.get((cell, arm), 0)
            marker = "✓" if n >= N_TARGET else " "
            row += f"{n}/{N_TARGET}{marker:<14}"
        print(row, file=file)
    total = sum(by_key.values())
    target_total = len(CELLS) * len(ARMS) * N_TARGET
    pct = (100.0 * total / target_total) if target_total else 0.0
    print(f"\n  total: {total}/{target_total}  ({pct:.1f}%)", file=file)


def write_csv(trials: list[dict], path: Path):
    """Per-trial flat CSV for the supplement."""
    fields = ["cell", "arm", "trial", "fixed_count", "patch_applied",
              "patch_syntax_valid", "duration_ms", "cost_usd"]
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for t in sorted(trials, key=lambda x: (x["cell"], x["arm"], x["trial"])):
            w.writerow([t.get(k, "") for k in fields])
    print(f"  wrote {path}", file=sys.stderr)


def write_md(trials: list[dict], agg: dict, h_results: list, decisions: list, path: Path):
    """Markdown fragment for paper §11.2."""
    lines = ["# v5.3 Length-Matched Ablation Results", ""]
    lines.append(f"Pre-registration: `{PREREG_PATH.relative_to(REPO_ROOT)}`. ")
    lines.append(f"Trials loaded: {len(trials)}.")
    lines.append("")

    # Per-cell × arm table
    lines.append("## Per-cell × arm fix counts (mean ± SD)")
    lines.append("")
    lines.append("| Cell | A. Control | B. NCAST | C. Random tokens | D. Source padding |")
    lines.append("|---|---|---|---|---|")
    for cell in CELLS:
        cells = []
        for arm in ARMS:
            row = agg.get((cell, arm))
            if row is None or row["n"] == 0:
                cells.append("—")
            else:
                cells.append(f"{row['mean']:.2f} ± {row['sd']:.2f} (n={row['n']})")
        lines.append(f"| {cell} | " + " | ".join(cells) + " |")
    lines.append("")

    # Hypothesis results
    lines.append("## Pre-registered hypotheses")
    lines.append("")
    lines.append("| H | Claim | n_pairs | mean Δ | 95% CI (bootstrap) | Wilcoxon W | p (two-sided) | Holm-reject? |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r, rej in zip(h_results, decisions):
        p_str = "< 1e-4" if r["p"] < 1e-4 else f"{r['p']:.4f}"
        ci = f"[{r['ci_lo']:+.2f}, {r['ci_hi']:+.2f}]"
        rej_str = "**reject**" if rej else "no"
        lines.append(f"| {r['name']} | {r['claim']} | {r['n_pairs']} | "
                     f"{r['mean_diff']:+.2f} | {ci} | {r['W']:.1f} | {p_str} | {rej_str} |")
    lines.append("")

    path.write_text("\n".join(lines) + "\n")
    print(f"  wrote {path}", file=sys.stderr)


def write_heatmap(trials: list[dict], path: Path):
    """18 bugs × 12 (cell, arm) heatmap of per-bug fix rate."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError as e:
        print(f"  WARN: heatmap skipped, matplotlib missing: {e}", file=sys.stderr)
        return

    sys.path.insert(0, str(REPO_ROOT / "benchmarks" / "driftbench"))
    try:
        from bug_signatures import SIGNATURES  # noqa: E402
    except ImportError:
        print("  WARN: heatmap skipped, bug_signatures import failed", file=sys.stderr)
        return
    bug_names = sorted(SIGNATURES)

    columns = [(c, a) for c in CELLS for a in ARMS]
    matrix = np.full((len(bug_names), len(columns)), np.nan)

    for col_idx, (cell, arm) in enumerate(columns):
        cell_arm_trials = [t for t in trials if t["cell"] == cell and t["arm"] == arm]
        if not cell_arm_trials:
            continue
        n = len(cell_arm_trials)
        for row_idx, bug in enumerate(bug_names):
            fix_count = sum(1 for t in cell_arm_trials if bug in t["fixed_bugs"])
            matrix[row_idx, col_idx] = fix_count / n

    _, ax = plt.subplots(figsize=(11, 9))
    im = ax.imshow(matrix, aspect="auto", cmap="RdYlGn", vmin=0, vmax=1)
    ax.set_xticks(range(len(columns)))
    ax.set_xticklabels([f"{c}\n{a}" for c, a in columns], rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(bug_names)))
    ax.set_yticklabels(bug_names, fontsize=8)
    ax.set_title("v5.3 length-matched ablation — per-bug fix rate by (cell, arm)")
    cb = plt.colorbar(im, ax=ax, label="fix rate (0=never, 1=always)")
    cb.ax.tick_params(labelsize=8)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"  wrote {path}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", default=None,
                        help="single directory of trial JSONs (legacy; default scans BOTH "
                             "Anthropic and OpenAI ablation dirs)")
    parser.add_argument("--partial", action="store_true",
                        help="print summary even if data incomplete")
    parser.add_argument("--csv", help="write per-trial CSV to this path")
    parser.add_argument("--md", help="write markdown fragment to this path")
    parser.add_argument("--heatmap", help="write 18-bug heatmap PNG to this path")
    args = parser.parse_args()

    rd = Path(args.results_dir) if args.results_dir else None
    trials = load_trials(rd)
    print(f"Loaded {len(trials)} trials from {args.results_dir or '[Anthropic + OpenAI ablation dirs]'}")

    print_progress(trials)

    expected_total = len(CELLS) * len(ARMS) * N_TARGET
    if len(trials) < expected_total and not args.partial:
        print(f"\nIncomplete data ({len(trials)} of {expected_total}). "
              f"Pass --partial to compute summary anyway, or wait for trials to finish.",
              file=sys.stderr)
        return

    agg = aggregate(trials)
    print_per_cell_arm_table(agg)
    h_results, decisions = print_hypothesis_tests(trials)
    print_h4_dose_response(agg)

    if args.csv:
        write_csv(trials, Path(args.csv))
    if args.md:
        write_md(trials, agg, h_results, decisions, Path(args.md))
    if args.heatmap:
        write_heatmap(trials, Path(args.heatmap))


if __name__ == "__main__":
    main()
