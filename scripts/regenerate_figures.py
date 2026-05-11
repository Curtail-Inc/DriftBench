#!/usr/bin/env python3
# ABOUTME: Regenerates fig1/2/3 in docs/paper_v5/figures/ for the 17-model v5 lineup.
# ABOUTME: Reads aggregates from analyze_driftbench_agent.py output and emits PNGs.

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _v5_lineup import (
    CURTAIL_CHARCOAL,
    CURTAIL_GREEN,
    CURTAIL_GREY,
    CURTAIL_RED,
    LINEUP,
    REPO,
    RESULTS_DIRS,
)

sys.path.insert(0, str(REPO))
from api_pricing import compute_api_cost  # noqa: E402

OUT = Path(__file__).parent / "figures"
OUT.mkdir(exist_ok=True)


def load_cells():
    """Return {(provider, model): {'control': [...trials], 'treatment': [...]}} of metrics."""
    cells = defaultdict(lambda: {"control": [], "treatment": []})
    for d in RESULTS_DIRS:
        for path in sorted(d.glob("*trial[0-9]*.json")):
            if path.name.endswith("_raw.json"):
                continue
            try:
                data = json.loads(path.read_text())
                if not isinstance(data, dict):
                    continue
                model = data.get("model", "")
                provider = data.get("provider") or ""
                if not provider:
                    # Infer provider from model name (matches analyze_driftbench_agent.py logic)
                    if "haiku" in model or "sonnet" in model or "opus" in model:
                        provider = "anthropic"
                    elif model.startswith("gpt-"):
                        provider = "openai"
                    elif model.startswith("gemini"):
                        provider = "gemini"
                    elif model.startswith("grok"):
                        provider = "grok"
                    elif model.startswith("qwen"):
                        provider = "openrouter-qwen"
                    elif model.startswith("deepseek"):
                        provider = "openrouter-deepseek"
                cond = data.get("condition", "")
                if cond not in ("control", "treatment"):
                    continue
                # Use recorded cost_usd if non-zero; otherwise compute API-equivalent
                # cost from token counts (handles subscription-billed Codex/Anthropic).
                cost = data.get("cost_usd", 0) or 0
                if cost == 0:
                    try:
                        cost = compute_api_cost(
                            model,
                            input_tokens=data.get("input_tokens", 0) or 0,
                            output_tokens=data.get("output_tokens", 0) or 0,
                            cache_read_tokens=data.get("cache_read_tokens", 0) or 0,
                            cache_creation_tokens=data.get("cache_creation_tokens", 0) or 0,
                        )
                    except Exception:
                        cost = 0
                cells[(provider, model)][cond].append({
                    "fixed": data.get("fixed_count", 0),
                    "cost": cost,
                    "duration_s": (data.get("duration_ms", 0) or 0) / 1000.0,
                })
            except Exception:
                continue
    return cells


def get_stats(cell, key):
    """Return (mean, stdev) for a metric across trials."""
    if not cell:
        return (0.0, 0.0)
    vals = [t[key] for t in cell]
    return (statistics.mean(vals), statistics.stdev(vals) if len(vals) > 1 else 0.0)


def figure1(cells):
    """Bar chart: control vs treatment fix rate per model."""
    labels = [x[0] for x in LINEUP]
    ctrl_means, ctrl_sd, trt_means, trt_sd = [], [], [], []
    for _, prov, model in LINEUP:
        c = cells.get((prov, model), {"control": [], "treatment": []})
        cm, csd = get_stats(c["control"], "fixed")
        tm, tsd = get_stats(c["treatment"], "fixed")
        ctrl_means.append(cm)
        ctrl_sd.append(csd)
        trt_means.append(tm)
        trt_sd.append(tsd)

    n = len(labels)
    x = np.arange(n)
    width = 0.4

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.bar(
        x - width / 2,
        ctrl_means,
        width,
        yerr=ctrl_sd,
        label="Control (no ReGrade)",
        color=CURTAIL_GREY,
        edgecolor=CURTAIL_CHARCOAL,
        linewidth=0.5,
        capsize=3,
    )
    ax.bar(
        x + width / 2,
        trt_means,
        width,
        yerr=trt_sd,
        label="Treatment (with ReGrade)",
        color=CURTAIL_RED,
        edgecolor=CURTAIL_CHARCOAL,
        linewidth=0.5,
        capsize=3,
    )

    ax.axhline(y=18, color=CURTAIL_CHARCOAL, linestyle="--", linewidth=0.7, alpha=0.5)
    ax.text(n - 0.5, 18.3, "ceiling = 18", fontsize=8, ha="right", color=CURTAIL_CHARCOAL)

    ax.set_ylabel("Bug signatures fixed (out of 18)", fontsize=11)
    ax.set_title(
        "Figure 1: DriftBench Agent-Mode Blind Rescue by Model\n"
        "(17 models, 6 providers, n=3 per cell unless noted)",
        fontsize=12,
        pad=12,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=9)
    ax.set_ylim(0, 20)
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3, linestyle=":")
    ax.set_axisbelow(True)

    plt.tight_layout()
    out = OUT / "fig1_agent_rescue.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved {out}")


def figure2(cells):
    """Bar chart: control σ vs treatment σ per model (variance)."""
    labels = [x[0] for x in LINEUP]
    ctrl_sd, trt_sd = [], []
    for _, prov, model in LINEUP:
        c = cells.get((prov, model), {"control": [], "treatment": []})
        _, csd = get_stats(c["control"], "fixed")
        _, tsd = get_stats(c["treatment"], "fixed")
        ctrl_sd.append(csd)
        trt_sd.append(tsd)

    n = len(labels)
    x = np.arange(n)
    width = 0.4

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.bar(
        x - width / 2, ctrl_sd, width, label="Control σ", color=CURTAIL_GREY, edgecolor=CURTAIL_CHARCOAL, linewidth=0.5
    )
    ax.bar(
        x + width / 2, trt_sd, width, label="Treatment σ", color=CURTAIL_RED, edgecolor=CURTAIL_CHARCOAL, linewidth=0.5
    )

    ax.set_ylabel("Standard deviation of fix count across trials", fontsize=11)
    ax.set_title(
        "Figure 2: Variance Reduction with ReGrade (Trial-to-Trial σ)\n"
        "Lower bars = more deterministic outcomes; σ=0 = every trial identical",
        fontsize=12,
        pad=12,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=9)
    ax.set_ylim(0, max(max(ctrl_sd, default=0), max(trt_sd, default=0)) * 1.15 + 0.5)
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3, linestyle=":")
    ax.set_axisbelow(True)

    # Annotate σ=0 cells only — must have BOTH a real treatment trial set AND σ ≈ 0.
    # Cells with no data at all (zero-length treatment list) should not be annotated.
    for i, t in enumerate(trt_sd):
        _, prov, model = LINEUP[i]
        c = cells.get((prov, model), {"treatment": []})
        has_trials = len(c.get("treatment", [])) >= 2
        if has_trials and t < 0.05:
            ax.annotate(
                "σ=0",
                xy=(i + width / 2, 0.18),
                ha="center",
                fontsize=8,
                color=CURTAIL_GREEN,
                fontweight="bold",
            )

    plt.tight_layout()
    out = OUT / "fig2_variance.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved {out}")


def figure3(cells):
    """Log-scale cost-per-bug control vs treatment per model."""
    labels = [x[0] for x in LINEUP]
    ctrl_cpb, trt_cpb = [], []
    for _, prov, model in LINEUP:
        c = cells.get((prov, model), {"control": [], "treatment": []})
        cm_fix, _ = get_stats(c["control"], "fixed")
        tm_fix, _ = get_stats(c["treatment"], "fixed")
        cm_cost, _ = get_stats(c["control"], "cost")
        tm_cost, _ = get_stats(c["treatment"], "cost")
        ctrl_cpb.append(cm_cost / cm_fix if cm_fix > 0 else 0)
        trt_cpb.append(tm_cost / tm_fix if tm_fix > 0 else 0)

    n = len(labels)
    x = np.arange(n)
    width = 0.4

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.bar(
        x - width / 2,
        ctrl_cpb,
        width,
        label="Control $/bug",
        color=CURTAIL_GREY,
        edgecolor=CURTAIL_CHARCOAL,
        linewidth=0.5,
    )
    ax.bar(
        x + width / 2,
        trt_cpb,
        width,
        label="Treatment $/bug",
        color=CURTAIL_RED,
        edgecolor=CURTAIL_CHARCOAL,
        linewidth=0.5,
    )

    ax.set_yscale("log")
    ax.set_ylabel("Cost per bug fixed (USD, API-equivalent, log scale)", fontsize=11)
    ax.set_title(
        "Figure 3: Cost Per Bug Fixed, Control vs Treatment\n"
        "(Log scale; lower = cheaper to operate per bug eliminated)",
        fontsize=12,
        pad=12,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=9)
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3, linestyle=":", which="both")
    ax.set_axisbelow(True)

    # Annotate ★ recommended pairings (≥14/18 fix rate AND under $0.10/bug treatment)
    for i, ((label, prov, model), tcpb) in enumerate(zip(LINEUP, trt_cpb)):
        c = cells.get((prov, model), {"control": [], "treatment": []})
        tm_fix, _ = get_stats(c["treatment"], "fixed")
        if tm_fix >= 14 and tcpb < 0.10 and tcpb > 0:
            ax.annotate(
                "★",
                xy=(i + width / 2, tcpb),
                xytext=(i + width / 2, tcpb * 1.5),
                ha="center",
                fontsize=14,
                color="#b8860b",
                fontweight="bold",
            )

    plt.tight_layout()
    out = OUT / "fig3_cost_per_bug.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved {out}")


if __name__ == "__main__":
    cells = load_cells()
    figure1(cells)
    figure2(cells)
    figure3(cells)
    print("\nAll three figures regenerated for the 17-model lineup.")
