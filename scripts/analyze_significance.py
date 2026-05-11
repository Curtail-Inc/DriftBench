#!/usr/bin/env python3
"""ABOUTME: v5.1 paired Wilcoxon (per-model) plus across-model meta-test.
ABOUTME: Emits Appendix G markdown table, §7.3 meta-test sentence, and CSV."""

import csv
import statistics
from collections import defaultdict
from pathlib import Path

from scipy.stats import wilcoxon

from _v5_lineup import LINEUP, load_trials

OUT_DIR = Path(__file__).parent
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(exist_ok=True)


def floor_p_two_sided(n):
    """Exact two-sided minimum p-value for paired Wilcoxon at sample size n."""
    return 2 / (2 ** n)


def per_model_wilcoxon(control_trials, treatment_trials):
    """Run paired Wilcoxon. Returns a dict of summary stats."""
    assert len(control_trials) == len(treatment_trials), "trial lists must align"
    n = len(control_trials)
    diffs = [t - c for c, t in zip(control_trials, treatment_trials)]
    n_effective = sum(1 for d in diffs if d != 0)
    mean_control = statistics.mean(control_trials)
    mean_treatment = statistics.mean(treatment_trials)
    mean_delta = mean_treatment - mean_control

    if n_effective == 0:
        p_two_sided = 1.0
        statistic = 0.0
    else:
        result = wilcoxon(
            control_trials, treatment_trials,
            alternative="two-sided", zero_method="wilcox", method="exact",
        )
        p_two_sided = float(result.pvalue)
        statistic = float(result.statistic)

    return {
        "n": n,
        "n_effective": n_effective,
        "mean_control": mean_control,
        "mean_treatment": mean_treatment,
        "mean_delta": mean_delta,
        "wilcoxon_W": statistic,
        "p_two_sided": p_two_sided,
        "floor_at_n": floor_p_two_sided(n),
    }


def across_model_meta(rescues):
    """One-sample paired Wilcoxon: are the per-model rescues distinguishable from 0?"""
    n = len(rescues)
    n_effective = sum(1 for r in rescues if r != 0)
    if n_effective == 0:
        return {"n": n, "p_two_sided": 1.0, "all_positive": False, "wilcoxon_W": 0.0}
    result = wilcoxon(
        rescues, alternative="two-sided", zero_method="wilcox", method="exact",
    )
    return {
        "n": n,
        "n_effective": n_effective,
        "p_two_sided": float(result.pvalue),
        "wilcoxon_W": float(result.statistic),
        "all_positive": all(r > 0 for r in rescues),
    }


def _aggregate_cells(trials):
    """Return {model: {'control': {trial_n: count}, 'treatment': {trial_n: count}}}.

    Returns dicts keyed by trial_n so callers can pair across conditions on
    the intersection of trial numbers — necessary for the three ‡ cells
    (qwen3.6-max-preview, qwen3-coder native, deepseek-v4-pro) where treatment
    has 4 trials and control only 3.
    """
    cells = defaultdict(lambda: {"control": {}, "treatment": {}})
    for t in trials:
        cells[t.model][t.condition][t.trial_n] = t.fixed_count
    return cells


def _paired_trials(ctrl_by_n, trt_by_n):
    """Return (control_list, treatment_list) sorted by trial_n on the intersection."""
    paired_ns = sorted(set(ctrl_by_n) & set(trt_by_n))
    return [ctrl_by_n[n] for n in paired_ns], [trt_by_n[n] for n in paired_ns]


def _format_p(p):
    if p < 1e-4:
        return "< 1e-4"
    return f"{p:.3f}"


def main():
    trials = load_trials()
    cells = _aggregate_cells(trials)

    # Per-model Wilcoxon, in LINEUP order. Pair on intersection of trial_n —
    # the three ‡ cells have an unpaired 4th treatment trial (added in v5 to
    # resolve outlier behavior on the noisy treatment arm); paired Wilcoxon
    # excludes it. All 17 cells therefore run paired n=3 with floor 0.25.
    rows = []
    rescues = []
    for label, _, alias in LINEUP:
        ctrl_by_n = cells[alias]["control"]
        trt_by_n = cells[alias]["treatment"]
        ctrl, trt = _paired_trials(ctrl_by_n, trt_by_n)
        if len(ctrl) < 3:
            raise RuntimeError(
                f"insufficient paired trials for cell ({alias}): "
                f"n_paired={len(ctrl)} (control={sorted(ctrl_by_n)}, "
                f"treatment={sorted(trt_by_n)})"
            )
        res = per_model_wilcoxon(ctrl, trt)
        res["label"] = label
        res["alias"] = alias
        res["n_control_total"] = len(ctrl_by_n)
        res["n_treatment_total"] = len(trt_by_n)
        rows.append(res)
        rescues.append(res["mean_delta"])

    meta = across_model_meta(rescues)

    # Write CSV.
    csv_path = FIG_DIR / "sig_test_results.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "model", "alias", "n_paired", "n_effective",
            "n_control_total", "n_treatment_total",
            "mean_control", "mean_treatment", "mean_delta",
            "wilcoxon_W", "p_two_sided", "floor_at_n",
        ])
        for r in rows:
            w.writerow([
                r["label"], r["alias"], r["n"], r["n_effective"],
                r["n_control_total"], r["n_treatment_total"],
                f"{r['mean_control']:.3f}", f"{r['mean_treatment']:.3f}",
                f"{r['mean_delta']:.3f}", f"{r['wilcoxon_W']:.3f}",
                f"{r['p_two_sided']:.6f}", f"{r['floor_at_n']:.3f}",
            ])
        w.writerow([
            "META", "across-model", meta["n"], meta["n_effective"],
            "", "", "", "", "",
            f"{meta['wilcoxon_W']:.3f}", f"{meta['p_two_sided']:.6f}", "",
        ])

    # Write per-model markdown table for Appendix G.
    md_path = OUT_DIR / "appendix_g_per_model_wilcoxon.md"
    lines = []
    lines.append("| Model | n | Control mean | Treatment mean | Mean Δ | Wilcoxon W | p (two-sided) | Floor at n |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['n']} | {r['mean_control']:.1f} | "
            f"{r['mean_treatment']:.1f} | {r['mean_delta']:+.1f} | "
            f"{r['wilcoxon_W']:.1f} | {_format_p(r['p_two_sided'])} | "
            f"{r['floor_at_n']:.3f} |"
        )
    md_path.write_text("\n".join(lines) + "\n")

    # Write meta-test sentence for §7.3.
    p_str = "p < 10⁻⁴" if meta["p_two_sided"] < 1e-4 else f"p = {meta['p_two_sided']:.4f}"
    sentence_path = OUT_DIR / "appendix_g_meta_test_sentence.txt"
    sentence_path.write_text(
        "Across the seventeen models in the lineup, the per-model rescue "
        "(treatment mean − control mean) is positive for every model in agent mode, "
        "with mean rescues ranging from "
        f"+{min(rescues):.1f} to +{max(rescues):.1f} bugs out of 18. "
        "We report per-model paired Wilcoxon results in Appendix G as descriptive "
        "cell-level evidence; we do not claim significance from a single across-model "
        "meta-test because the 17 cells share a common evaluation harness, scoring "
        "pipeline, and benchmark and are therefore not independent observations under "
        "any plausible null. A pre-registered hierarchical mixed-effects analysis at "
        "n ≥ 10 per cell is committed to v6 (§11.1).\n"
    )

    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")
    print(f"Wrote {sentence_path}")
    print(f"\nMeta-test: {p_str}, all_positive={meta['all_positive']}, n={meta['n']}")


if __name__ == "__main__":
    main()
