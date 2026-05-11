#!/usr/bin/env python3
"""ABOUTME: v5.1 18×17 bug-difficulty heatmaps (control + treatment) + delta panel.
ABOUTME: Emits fig4 + fig4b PNGs and the underlying CSV."""

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np

from _v5_lineup import (
    CANONICAL_BUGS,
    CURTAIL_CHARCOAL,
    CURTAIL_GREEN,
    CURTAIL_RED,
    LINEUP,
    load_trials,
)

OUT_DIR = Path(__file__).parent
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(exist_ok=True)


def build_rate_matrix(trials):
    """Return {bug: {alias: {condition: fix_rate}}} where fix_rate = fixes/n_trials."""
    by_cell = defaultdict(list)
    for t in trials:
        by_cell[(t.model, t.condition)].append(t.fixed_bugs)

    matrix = {}
    aliases_in_lineup = [alias for _, _, alias in LINEUP]
    for bug in CANONICAL_BUGS:
        per_model = {}
        for alias in aliases_in_lineup:
            per_cond = {}
            for cond in ("control", "treatment"):
                trial_sets = by_cell.get((alias, cond), [])
                if not trial_sets:
                    raise RuntimeError(f"no trials for cell ({alias}, {cond})")
                fixes = sum(1 for s in trial_sets if bug in s)
                per_cond[cond] = fixes / len(trial_sets)
            per_model[alias] = per_cond
        matrix[bug] = per_model
    return matrix


def sort_bugs_by_control_ascending(matrix):
    """Return bug ids sorted by mean control fix rate across LINEUP, ascending."""
    aliases = [alias for _, _, alias in LINEUP]
    def mean_control(bug):
        return sum(matrix[bug][a]["control"] for a in aliases) / len(aliases)
    return sorted(CANONICAL_BUGS, key=mean_control)


def _provider_dividers():
    """Return a list of column-index positions where vertical dividers should be drawn."""
    dividers = []
    last_provider = None
    for i, (_, prov, _) in enumerate(LINEUP):
        if last_provider is not None and prov != last_provider:
            dividers.append(i - 0.5)
        last_provider = prov
    return dividers


def _heatmap_axes(ax, data, x_labels, y_labels, cmap, vmin, vmax, annotate_threshold,
                  show_x_labels=True):
    im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
    ax.set_yticks(np.arange(len(y_labels)))
    ax.set_yticklabels(y_labels, fontsize=8, family="monospace")
    if show_x_labels:
        ax.set_xticks(np.arange(len(x_labels)))
        ax.set_xticklabels(x_labels, rotation=45, ha="right", fontsize=8)
    else:
        ax.set_xticks([])
    for x in _provider_dividers():
        ax.axvline(x, color=CURTAIL_CHARCOAL, linewidth=0.6, alpha=0.7)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            if abs(v) >= annotate_threshold:
                # Pick text color for contrast: dark on light cells, white on dark.
                color = "white" if abs(v) > 0.7 else CURTAIL_CHARCOAL
                ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                        fontsize=6, color=color)
    return im


def main():
    trials = load_trials()
    matrix = build_rate_matrix(trials)
    sorted_bugs = sort_bugs_by_control_ascending(matrix)

    aliases = [alias for _, _, alias in LINEUP]
    labels = [label for label, _, _ in LINEUP]

    # Build numeric arrays.
    control_arr = np.array([
        [matrix[b][a]["control"] for a in aliases]
        for b in sorted_bugs
    ])
    treatment_arr = np.array([
        [matrix[b][a]["treatment"] for a in aliases]
        for b in sorted_bugs
    ])
    delta_arr = treatment_arr - control_arr

    # CSV: long format, one row per (bug, model, condition).
    csv_path = FIG_DIR / "fig4_bug_difficulty.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bug_id", "model", "condition", "fix_rate"])
        for bug in sorted_bugs:
            for alias in aliases:
                for cond in ("control", "treatment"):
                    w.writerow([bug, alias, cond, f"{matrix[bug][alias][cond]:.4f}"])

    # Figure 4: stacked control + treatment heatmaps.
    cmap_control = mcolors.LinearSegmentedColormap.from_list(
        "ctrl", ["white", CURTAIL_CHARCOAL])
    cmap_treatment = mcolors.LinearSegmentedColormap.from_list(
        "trt", ["white", CURTAIL_RED])

    fig, (ax_c, ax_t) = plt.subplots(2, 1, figsize=(14, 10), sharex=True,
                                     gridspec_kw={"hspace": 0.18})
    im_c = _heatmap_axes(ax_c, control_arr, labels, sorted_bugs,
                         cmap_control, 0.0, 1.0, 0.5, show_x_labels=False)
    im_t = _heatmap_axes(ax_t, treatment_arr, labels, sorted_bugs,
                         cmap_treatment, 0.0, 1.0, 0.5, show_x_labels=True)
    ax_c.set_title("Control: per-bug fix rates across 17 models", fontsize=11, pad=8)
    ax_t.set_title("Treatment (ReGrade): per-bug fix rates across 17 models",
                   fontsize=11, pad=8)
    fig.colorbar(im_c, ax=ax_c, fraction=0.018, pad=0.01).set_label("Fix rate", fontsize=9)
    fig.colorbar(im_t, ax=ax_t, fraction=0.018, pad=0.01).set_label("Fix rate", fontsize=9)
    fig.suptitle(
        "Figure 4: Bug-Level Coverage Heatmaps\n"
        "Rows sorted by control fix rate ascending (hardest at top)",
        fontsize=12,
    )
    fig_path = FIG_DIR / "fig4_bug_difficulty.png"
    plt.savefig(fig_path, dpi=180, bbox_inches="tight")
    plt.close()

    # Figure 4b: delta heatmap (diverging green/red).
    cmap_delta = mcolors.LinearSegmentedColormap.from_list(
        "delta", [CURTAIL_RED, "white", CURTAIL_GREEN])
    fig2, ax_d = plt.subplots(figsize=(14, 6))
    im_d = _heatmap_axes(ax_d, delta_arr, labels, sorted_bugs,
                         cmap_delta, -1.0, 1.0, 0.5, show_x_labels=True)
    ax_d.set_title("Figure 4b: ReGrade rescue per (bug, model) cell\n"
                   "Green = lift, Red = anti-rescue, White = no change",
                   fontsize=11, pad=8)
    fig2.colorbar(im_d, ax=ax_d, fraction=0.018, pad=0.01).set_label(
        "Treatment − Control", fontsize=9)
    fig_b_path = FIG_DIR / "fig4b_bug_difficulty_delta.png"
    plt.savefig(fig_b_path, dpi=180, bbox_inches="tight")
    plt.close()

    # Quick summary printout to inform §7.4.1 prose. Uses ≤1/3 and ≥2/3 (inclusive
    # at the boundary) so the count is stable across float precision — strict <1/3
    # excludes cells with exactly 1/3 control rate at full precision but includes
    # them when round-tripped through the 4-decimal CSV (0.3333 < 1/3 in float).
    cells_lifted = sum(
        1
        for bug in sorted_bugs
        for a in aliases
        if matrix[bug][a]["control"] <= 1 / 3 + 1e-9 and matrix[bug][a]["treatment"] >= 2 / 3 - 1e-9
    )
    cells_anti = sum(
        1
        for bug in sorted_bugs
        for a in aliases
        if matrix[bug][a]["treatment"] < matrix[bug][a]["control"]
    )
    hardest_3 = sorted_bugs[:3]
    total_cells = len(CANONICAL_BUGS) * len(LINEUP)

    print(f"Wrote {csv_path}")
    print(f"Wrote {fig_path}")
    print(f"Wrote {fig_b_path}")
    print(f"\nHardest 3 bugs in control (fleet-mean ascending): {hardest_3}")
    print(f"Cells lifted from ≤1/3 to ≥2/3: {cells_lifted} (out of {total_cells} total).")
    print(f"Anti-rescue cells (treatment < control): {cells_anti}.")


if __name__ == "__main__":
    main()
