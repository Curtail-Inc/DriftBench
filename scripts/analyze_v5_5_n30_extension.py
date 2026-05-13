"""ABOUTME: v5.5 n=30 robustness-extension analyzer.
ABOUTME: Implements the analysis plan pre-registered at docs/paper_v5/preregistration_2026-05-11_n30_robustness_extension.md (commit 7d317d4 + amendment 8842284).

Usage:
    .venv/bin/python3 docs/paper_v5/analyze_v5_5_n30_extension.py            # full n=30 report + n=10 side-by-side
    .venv/bin/python3 docs/paper_v5/analyze_v5_5_n30_extension.py --n 10     # reproduce v5.4 n=10 numbers
    .venv/bin/python3 docs/paper_v5/analyze_v5_5_n30_extension.py --csv out.csv --md out.md

Pre-reg compliance:
    - Hypotheses H1/H2/H3 unchanged from v5.3+v5.4 (§2)
    - Same arms unchanged (§3.2)
    - Same payload generator unchanged (§3.4)
    - Per-cell trial trial_n ∈ [1, n] used as the corpus slice (§3.3)
    - Paired Wilcoxon signed-rank, two-sided, alpha=0.05 (§5.1)
    - Bootstrap 95% CI via 10,000 resamples, deterministic seed 20260511 (§5.1)
    - Holm-Bonferroni step-down at alpha=0.05 family-wise applied independently
      to (a) the n=30 family and (b) the n=10 family (§5.2)
    - Per-cell breakdown reported separately (§5.3)
    - Side-by-side n=10 vs n=30 table for the 5 cells × 3 hypotheses (§5.4)
"""

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

# Import shared building blocks from v5.3 analyzer
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
from analyze_v5_3_ablation import (
    load_trials,
    paired_per_trial,
    wilcoxon_paired,
    bootstrap_ci,
    holm_bonferroni,
    ARMS,
)

PREREG_PATH = REPO_ROOT / "docs" / "paper_v5" / "preregistration_2026-05-11_n30_robustness_extension.md"

# v5.5 pre-reg §3.1: the five subscription cells. Pooled-cell tests use all 5.
SUBSCRIPTION_CELLS = ["haiku", "sonnet", "opus", "gpt-5.4", "gpt-5.5"]

# Pre-reg §5.1: deterministic bootstrap seed
BOOTSTRAP_SEED = 20260511


def slice_to_n(trials: list[dict], n: int) -> list[dict]:
    """Return only trials with 1 <= trial_n <= n.

    Per pre-reg §3.3, trial-number partitioning is how we reproduce
    the v5.4 n=10 corpus from the same disk state (n=10 keeps trials 1-10;
    n=30 keeps trials 1-30, which is everything).
    """
    return [t for t in trials if 1 <= t.get("trial", 0) <= n]


def per_cell_arm_stats(trials: list[dict]) -> dict:
    """For each (cell, arm), compute n, mean fix count, stdev."""
    out: dict[tuple[str, str], dict] = {}
    for c in SUBSCRIPTION_CELLS:
        for a in ARMS:
            xs = [t["fixed_count"] for t in trials if t["cell"] == c and t["arm"] == a]
            xs = sorted(xs, key=lambda v: v)  # deterministic
            mean = statistics.mean(xs) if xs else float("nan")
            sd = statistics.stdev(xs) if len(xs) >= 2 else 0.0
            out[(c, a)] = {"n": len(xs), "mean": mean, "stdev": sd, "values": xs}
    return out


def pooled_paired_test(trials: list[dict], arm_a: str, arm_b: str) -> dict:
    """Run paired Wilcoxon on the pooled corpus across all 5 subscription cells.

    For each (cell, trial_n) where both arm_a and arm_b have an entry,
    take the pair (fixed_a, fixed_b). This is the primary test per pre-reg §5.1.
    """
    a_vals: list[int] = []
    b_vals: list[int] = []
    diffs: list[int] = []
    by_cell: dict[str, list[int]] = defaultdict(list)
    # Index by (cell, trial_n, arm)
    idx: dict[tuple[str, int, str], int] = {}
    for t in trials:
        c = t["cell"]
        if c not in SUBSCRIPTION_CELLS:
            continue
        idx[(c, t["trial"], t["arm"])] = t["fixed_count"]
    for c in SUBSCRIPTION_CELLS:
        for tn in range(1, 31):
            fa = idx.get((c, tn, arm_a))
            fb = idx.get((c, tn, arm_b))
            if fa is None or fb is None:
                continue
            a_vals.append(fa)
            b_vals.append(fb)
            diffs.append(fa - fb)
            by_cell[c].append(fa - fb)
    if not diffs:
        return {"n_pairs": 0}
    w = wilcoxon_paired(a_vals, b_vals)
    ci_lo, ci_hi = bootstrap_ci(diffs, n_resamples=10_000, alpha=0.05)
    return {
        "n_pairs": len(diffs),
        "mean_diff": statistics.mean(diffs),
        "stdev_diff": statistics.stdev(diffs) if len(diffs) >= 2 else 0.0,
        "wilcoxon": w,
        "ci_lo": ci_lo,
        "ci_hi": ci_hi,
        "by_cell_diffs": dict(by_cell),
    }


def per_cell_paired_test(trials: list[dict], cell: str, arm_a: str, arm_b: str) -> dict:
    """Same as pooled_paired_test but restricted to a single cell. Used for §5.3."""
    a_vals, b_vals = paired_per_trial(
        [t for t in trials if t["cell"] == cell],
        arm_a, arm_b,
    )
    if not a_vals:
        return {"n_pairs": 0}
    diffs = [a - b for a, b in zip(a_vals, b_vals)]
    w = wilcoxon_paired(a_vals, b_vals)
    ci_lo, ci_hi = bootstrap_ci(diffs, n_resamples=10_000, alpha=0.05)
    return {
        "n_pairs": len(diffs),
        "mean_diff": statistics.mean(diffs),
        "stdev_diff": statistics.stdev(diffs) if len(diffs) >= 2 else 0.0,
        "wilcoxon": w,
        "ci_lo": ci_lo,
        "ci_hi": ci_hi,
    }


def report_hypothesis_family(label: str, trials: list[dict], file=sys.stdout):
    """Run H1/H2/H3 on the given corpus slice and report with Holm-Bonferroni."""
    H1 = pooled_paired_test(trials, "ncast", "control")
    H2 = pooled_paired_test(trials, "ncast", "random_tokens")
    H3 = pooled_paired_test(trials, "ncast", "source_padding")

    print(f"\n=== {label} primary hypotheses (pooled across {len(SUBSCRIPTION_CELLS)} cells) ===", file=file)
    print(f"  H1 (NCAST vs control):", _fmt_test(H1), file=file)
    print(f"  H2 (NCAST vs random_tokens):", _fmt_test(H2), file=file)
    print(f"  H3 (NCAST vs source_padding):", _fmt_test(H3), file=file)

    p_values = [h.get("wilcoxon", {}).get("p_two_sided", 1.0) for h in (H1, H2, H3)]
    rejected = holm_bonferroni(p_values, alpha=0.05)
    print(f"  Holm-Bonferroni at alpha=0.05 family-wise:", file=file)
    for name, p, rej in zip(["H1", "H2", "H3"], p_values, rejected):
        print(f"    {name}: p={p:.4g}  reject={rej}", file=file)
    return {"H1": H1, "H2": H2, "H3": H3, "rejected": rejected, "p_values": p_values}


def report_per_cell_breakdown(label: str, trials: list[dict], file=sys.stdout):
    """§5.3: per-cell mean fix per arm + per-cell Wilcoxon on (NCAST vs source_padding)."""
    stats = per_cell_arm_stats(trials)
    print(f"\n=== {label} per-cell breakdown ===", file=file)
    print(f"  cell           arm              n   mean   sd", file=file)
    for c in SUBSCRIPTION_CELLS:
        for a in ARMS:
            s = stats[(c, a)]
            print(f"  {c:14s} {a:16s} {s['n']:3d}  {s['mean']:5.2f}  {s['stdev']:5.2f}", file=file)
        # the conservative arm comparison
        pc = per_cell_paired_test(trials, c, "ncast", "source_padding")
        if pc.get("n_pairs", 0) > 0:
            print(f"    [B-D] mean rescue: {pc['mean_diff']:+.2f}  "
                  f"95% CI [{pc['ci_lo']:+.2f}, {pc['ci_hi']:+.2f}]  "
                  f"n_pairs={pc['n_pairs']}", file=file)


def report_side_by_side(trials_full: list[dict], file=sys.stdout):
    """§5.4: pre/post comparison. n=10 (v5.4) vs n=30 (v5.5) for each cell × H1/H2/H3."""
    n10 = slice_to_n(trials_full, 10)
    n30 = slice_to_n(trials_full, 30)
    print(f"\n=== §11.2.1 side-by-side: n=10 (v5.4) vs n=30 (v5.5) ===", file=file)
    print(f"  per-cell mean rescue (mean(B) - mean(D)) with 95% bootstrap CI half-width:", file=file)
    print(f"  cell           |  n=10 mean_diff [CI half-width]  |  n=30 mean_diff [CI half-width]  |  CI tightening", file=file)
    for c in SUBSCRIPTION_CELLS:
        p10 = per_cell_paired_test(n10, c, "ncast", "source_padding")
        p30 = per_cell_paired_test(n30, c, "ncast", "source_padding")
        if not p10.get("n_pairs") or not p30.get("n_pairs"):
            print(f"  {c:14s} | (incomplete)", file=file)
            continue
        hw10 = (p10["ci_hi"] - p10["ci_lo"]) / 2
        hw30 = (p30["ci_hi"] - p30["ci_lo"]) / 2
        tighten = hw10 / hw30 if hw30 > 0 else float("inf")
        print(
            f"  {c:14s} | {p10['mean_diff']:+.2f} [±{hw10:.2f}] "
            f"| {p30['mean_diff']:+.2f} [±{hw30:.2f}] | {tighten:.2f}x tighter",
            file=file,
        )


def _fmt_test(r: dict) -> str:
    if r.get("n_pairs", 0) == 0:
        return "(no pairs)"
    w = r["wilcoxon"]
    stat = w.get("W", 0.0)
    return (
        f"n_pairs={r['n_pairs']:3d}  mean_diff={r['mean_diff']:+5.2f}  "
        f"95% CI [{r['ci_lo']:+5.2f}, {r['ci_hi']:+5.2f}]  "
        f"W={stat:.1f}  p={w.get('p_two_sided', float('nan')):.4g}"
    )


def main():
    ap = argparse.ArgumentParser(description="v5.5 n=30 robustness-extension analyzer")
    ap.add_argument("--n", type=int, default=30, help="Corpus slice: include trial_n in [1, N]. Default 30.")
    ap.add_argument("--csv", type=Path, help="Write per-trial flat CSV")
    ap.add_argument("--md", type=Path, help="Write markdown table fragment for paper §11.2.1")
    args = ap.parse_args()

    trials_full = load_trials()  # all trials from both dirs
    trials_sub = [t for t in trials_full if t.get("cell") in SUBSCRIPTION_CELLS]
    trials_n = slice_to_n(trials_sub, args.n)

    print(f"=== v5.5 n=30 Robustness Extension Analyzer ===")
    print(f"  Pre-reg: {PREREG_PATH.name}")
    print(f"  Corpus slice: n = {args.n} (trials 1..{args.n})")
    print(f"  Total trials in slice: {len(trials_n)}")
    print(f"  Expected: {len(SUBSCRIPTION_CELLS)} cells × {len(ARMS)} arms × {args.n} trials = "
          f"{len(SUBSCRIPTION_CELLS) * len(ARMS) * args.n}")

    # §5.1+§5.2 primary hypotheses
    report_hypothesis_family(f"n={args.n}", trials_n)

    # §5.3 per-cell breakdown
    report_per_cell_breakdown(f"n={args.n}", trials_n)

    # §5.4 side-by-side n=10 vs n=30 (only meaningful when full corpus available)
    if args.n >= 30:
        report_side_by_side(trials_sub)

    if args.csv:
        write_csv(trials_n, args.csv)
        print(f"\nWrote per-trial CSV: {args.csv}")

    if args.md:
        write_md_fragment(trials_sub, args.md)
        print(f"Wrote markdown fragment: {args.md}")


def write_csv(trials: list[dict], path: Path):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cell", "arm", "trial_n", "fixed_count", "num_turns", "cost_usd", "patch_applied"])
        for t in sorted(trials, key=lambda r: (r["cell"], r["arm"], r["trial"])):
            w.writerow([
                t["cell"], t["arm"], t["trial"],
                t.get("fixed_count"), t.get("num_turns"),
                t.get("cost_usd"), t.get("patch_applied"),
            ])


def write_md_fragment(trials_sub: list[dict], path: Path):
    """Write the §11.2.1 markdown table fragment for paper integration."""
    n10 = slice_to_n(trials_sub, 10)
    n30 = slice_to_n(trials_sub, 30)
    lines = []
    lines.append("### §11.2.1 Robustness extension: n=30 results\n")
    lines.append("Pre-registered at `docs/paper_v5/preregistration_2026-05-11_n30_robustness_extension.md` (commit 7d317d4).\n")
    lines.append("\n**Pooled paired Wilcoxon (5 subscription cells × n=30 trials per arm):**\n\n")
    lines.append("| Hypothesis | Comparison | n_pairs | mean_diff | 95% CI | W | p | Holm reject? |\n")
    lines.append("|---|---|---|---|---|---|---|---|\n")
    for name, label, arm_b in [("H1", "NCAST vs control", "control"), ("H2", "NCAST vs random_tokens", "random_tokens"), ("H3", "NCAST vs source_padding", "source_padding")]:
        r = pooled_paired_test(n30, "ncast", arm_b)
        if r.get("n_pairs", 0):
            w = r["wilcoxon"]
            lines.append(
                f"| {name} | {label} | {r['n_pairs']} | {r['mean_diff']:+.2f} | "
                f"[{r['ci_lo']:+.2f}, {r['ci_hi']:+.2f}] | {w.get('statistic',0):.1f} | "
                f"{w.get('p_two_sided', 1.0):.4g} | (computed in analyzer; see stdout for Holm result) |\n"
            )
    lines.append("\n**Per-cell mean rescue (mean(NCAST) − mean(source_padding)), n=10 (v5.4) vs n=30 (v5.5):**\n\n")
    lines.append("| Cell | n=10 mean_diff [CI half-width] | n=30 mean_diff [CI half-width] | CI tightening |\n")
    lines.append("|---|---|---|---|\n")
    for c in SUBSCRIPTION_CELLS:
        p10 = per_cell_paired_test(n10, c, "ncast", "source_padding")
        p30 = per_cell_paired_test(n30, c, "ncast", "source_padding")
        if p10.get("n_pairs") and p30.get("n_pairs"):
            hw10 = (p10["ci_hi"] - p10["ci_lo"]) / 2
            hw30 = (p30["ci_hi"] - p30["ci_lo"]) / 2
            tighten = hw10 / hw30 if hw30 > 0 else float("inf")
            lines.append(
                f"| {c} | {p10['mean_diff']:+.2f} [±{hw10:.2f}] | "
                f"{p30['mean_diff']:+.2f} [±{hw30:.2f}] | {tighten:.2f}× |\n"
            )
    path.write_text("".join(lines))


if __name__ == "__main__":
    main()
