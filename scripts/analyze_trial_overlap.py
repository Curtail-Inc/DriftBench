#!/usr/bin/env python3
"""ABOUTME: v5.1 inter-trial Jaccard + per-bug Bernoulli-variance stability.
ABOUTME: Emits Table 7.1 markdown column, fig5 PNG, and stability CSV."""

import csv
import itertools
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _v5_lineup import (
    CANONICAL_BUGS,
    CURTAIL_CHARCOAL,
    CURTAIL_GREY,
    CURTAIL_RED,
    LINEUP,
    load_trials,
)

OUT_DIR = Path(__file__).parent
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(exist_ok=True)


def pairwise_jaccard(set_a, set_b):
    """|∩| / |∪|. Returns NaN when both sets are empty."""
    union = set_a | set_b
    if not union:
        return float("nan")
    return len(set_a & set_b) / len(union)


def cell_jaccard(trial_sets):
    """Average pairwise Jaccard across all C(n, 2) trial pairs in one cell.

    Pairs where both trials are empty contribute NaN, are excluded from the
    average. If every pair is NaN (every trial empty), returns NaN.
    """
    pairs = list(itertools.combinations(trial_sets, 2))
    js = [pairwise_jaccard(a, b) for a, b in pairs]
    real = [j for j in js if not math.isnan(j)]
    if not real:
        return float("nan")
    return statistics.mean(real)


def per_bug_stability(cells_for_bug):
    """Mean Bernoulli variance p*(1-p) across cells for a single bug.

    cells_for_bug: list of lists of booleans (one inner list per cell, one bool per trial).
    """
    variances = []
    for trials in cells_for_bug:
        if not trials:
            continue
        p = sum(trials) / len(trials)
        variances.append(p * (1 - p))
    if not variances:
        return 0.0
    return statistics.mean(variances)


def _aggregate_cells_to_sets(trials):
    """Return {(model, condition): [trial_set, ...]} ordered by trial_n."""
    by_cell = defaultdict(list)
    for t in trials:
        by_cell[(t.model, t.condition)].append((t.trial_n, t.fixed_bugs))
    return {key: [s for _, s in sorted(pairs)] for key, pairs in by_cell.items()}


def _format_jaccard(j):
    if math.isnan(j):
        return "NaN†"
    return f"{j:.2f}"


def main():
    trials = load_trials()
    cells = _aggregate_cells_to_sets(trials)

    # Per-cell Jaccard for each model in LINEUP, both conditions.
    jaccard_rows = []
    for label, _, alias in LINEUP:
        c_trials = cells.get((alias, "control"), [])
        t_trials = cells.get((alias, "treatment"), [])
        j_control = cell_jaccard(c_trials)
        j_treatment = cell_jaccard(t_trials)
        jaccard_rows.append({
            "label": label, "alias": alias,
            "j_control": j_control, "j_treatment": j_treatment,
            "n_control": len(c_trials), "n_treatment": len(t_trials),
        })

    # Per-bug stability across the 17 cells per condition.
    per_bug = {}
    for bug in CANONICAL_BUGS:
        ctrl_cells = []
        trt_cells = []
        for _, _, alias in LINEUP:
            c_sets = cells.get((alias, "control"), [])
            t_sets = cells.get((alias, "treatment"), [])
            ctrl_cells.append([bug in s for s in c_sets])
            trt_cells.append([bug in s for s in t_sets])
        per_bug[bug] = {
            "control_stability": per_bug_stability(ctrl_cells),
            "treatment_stability": per_bug_stability(trt_cells),
        }

    # Write Table 7.1 column markdown fragment.
    md_path = OUT_DIR / "table_7_1_jaccard_column.md"
    lines = ["| Model | Trial stability (J) |", "|---|---|"]
    for r in jaccard_rows:
        lines.append(
            f"| {r['label']} | {_format_jaccard(r['j_treatment'])} "
            f"(control {_format_jaccard(r['j_control'])}) |"
        )
    lines.append("")
    lines.append(
        "† NaN denotes a cell where every trial fixed zero bugs (Jaccard "
        "is undefined on the empty set; we exclude from cell averaging)."
    )
    md_path.write_text("\n".join(lines) + "\n")

    # Write fig5 stability CSV.
    csv_path = FIG_DIR / "fig5_bug_stability.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bug_id", "control_stability", "treatment_stability"])
        for bug, vals in per_bug.items():
            w.writerow([bug, f"{vals['control_stability']:.4f}", f"{vals['treatment_stability']:.4f}"])

    # Render fig5: horizontal bar chart, 18 bugs sorted by treatment stability ascending.
    sorted_bugs = sorted(CANONICAL_BUGS, key=lambda b: per_bug[b]["treatment_stability"])
    n = len(sorted_bugs)
    y = np.arange(n)
    height = 0.4
    ctrl = [per_bug[b]["control_stability"] for b in sorted_bugs]
    trt = [per_bug[b]["treatment_stability"] for b in sorted_bugs]

    fig, ax = plt.subplots(figsize=(11, 9))
    ax.barh(y - height / 2, ctrl, height, label="Control",
            color=CURTAIL_GREY, edgecolor=CURTAIL_CHARCOAL, linewidth=0.4)
    ax.barh(y + height / 2, trt, height, label="Treatment (ReGrade)",
            color=CURTAIL_RED, edgecolor=CURTAIL_CHARCOAL, linewidth=0.4)
    ax.set_yticks(y)
    ax.set_yticklabels(sorted_bugs, fontsize=9, family="monospace")
    ax.set_xlabel("Mean Bernoulli variance p(1−p) across 17 cells (lower = more deterministic)",
                  fontsize=10)
    ax.set_title(
        "Figure 5: Per-Bug Trial Stability, Control vs Treatment\n"
        "Sorted by treatment stability ascending (top = most stable in treatment)",
        fontsize=11, pad=10,
    )
    ax.invert_yaxis()
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(axis="x", alpha=0.3, linestyle=":")
    ax.set_axisbelow(True)
    plt.tight_layout()
    fig_path = FIG_DIR / "fig5_bug_stability.png"
    plt.savefig(fig_path, dpi=180, bbox_inches="tight")
    plt.close()

    # Quick summary printout.
    near_zero_treatment = sum(1 for b in CANONICAL_BUGS if per_bug[b]["treatment_stability"] < 0.05)
    print(f"Wrote {md_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {fig_path}")
    print(f"\n{near_zero_treatment} of 18 bugs have treatment stability < 0.05 (near-deterministic).")


if __name__ == "__main__":
    main()
