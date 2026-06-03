#!/usr/bin/env python3
# ABOUTME: Computes per-bug control vs treatment fix rates across the blind trial corpus,
# ABOUTME: showing the NCAST rescue concentrates on bugs whose wrongness is not in the code.
"""Reference-relativity analysis for DriftBench.

A silent behavioral regression is wrong only *relative to* the reference: a
serializer returning ``str(obj.id)`` is valid code emitting valid JSON; it is a
defect solely because the reference version returned an integer there. The fact
that establishes the defect lives in the behavioral comparison, not in the
candidate source. A control agent (no behavioral diff) can therefore only fix
such a bug when the change *also* leaves a tell inside the candidate -- an
internal contract it contradicts (a type hint, a declared field, a downstream
consumer) or a convention strong enough that "fix toward what this ought to do"
restores the reference behavior.

This predicts, and the data confirms, that the NCAST rescue is largest exactly
where the control fix rate is lowest. We quantify it two ways:

  * per-bug control vs treatment fix rate, macro-averaged with equal weight per
    model so the estimate is bug-intrinsic (not weighted by per-cell trial count)
  * the Spearman rank correlation between control fix rate and rescue

and surface the matched multi-site worked example (free-text null vs
foreign-key int->str) that isolates the effect to whether the change leaves a
tell.

Usage:
    python3 scripts/analyze_reference_relativity.py            # reads ../trials
    python3 scripts/analyze_reference_relativity.py --trials path/to/trials
"""

import argparse
import glob
import json
import os
from collections import defaultdict

CONTROL_ARMS = {"control"}
TREATMENT_ARMS = {"ncast", "treatment"}


def load(trials_dir):
    """Return (per-model-bug control, treatment, multisite control, treatment)."""
    ctrl = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    trt = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    ctrl_ms = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # fully-fixed
    trt_ms = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    ctrl_sites = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # sites cleared
    trt_sites = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    n = {"control": 0, "treatment": 0}

    for f in glob.glob(os.path.join(trials_dir, "*", "*.json")):
        if f.endswith("_raw.json"):
            continue
        try:
            o = json.load(open(f))
        except (ValueError, OSError):
            continue
        if not isinstance(o, dict) or not o.get("bug_scores") or o.get("is_error"):
            continue
        arm = (o.get("arm") or o.get("condition") or "").strip()
        model = o.get("model", "?")
        if arm in CONTROL_ARMS:
            bug, ms, sites = ctrl, ctrl_ms, ctrl_sites
            n["control"] += 1
        elif arm in TREATMENT_ARMS:
            bug, ms, sites = trt, trt_ms, trt_sites
            n["treatment"] += 1
        else:
            continue
        for sig, v in o["bug_scores"].items():
            bug[model][sig][1] += 1
            bug[model][sig][0] += 1 if v.get("fixed") else 0
        for sig, v in (o.get("multi_site_scores") or {}).items():
            ms[model][sig][1] += 1
            ms[model][sig][0] += 1 if v.get("fully_fixed") else 0
            sites[model][sig][0] += v.get("fixed_count", 0)
            sites[model][sig][1] += v.get("sites_total", 0)
    return ctrl, trt, ctrl_ms, trt_ms, ctrl_sites, trt_sites, n


def macro(tab, sig, models):
    """Mean over models of each model's fixed/total for `sig` (equal weight/model)."""
    rates = [tab[m][sig][0] / tab[m][sig][1] for m in models if tab[m][sig][1]]
    return 100.0 * sum(rates) / len(rates) if rates else 0.0


def spearman(xs, ys):
    def ranks(a):
        order = sorted(range(len(a)), key=lambda i: a[i])
        r = [0.0] * len(a)
        i = 0
        while i < len(a):
            j = i
            while j + 1 < len(a) and a[order[j + 1]] == a[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    vx = sum((v - mx) ** 2 for v in rx) ** 0.5
    vy = sum((v - my) ** 2 for v in ry) ** 0.5
    return cov / (vx * vy) if vx and vy else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--trials", default=os.path.join(here, "..", "trials"),
                    help="path to the trials/ directory (default: ../trials)")
    args = ap.parse_args()

    ctrl, trt, ctrl_ms, trt_ms, ctrl_sites, trt_sites, n = load(args.trials)
    models = sorted(set(ctrl) | set(trt))
    sigs = sorted({s for m in ctrl for s in ctrl[m]})

    print(f"Blind corpus: control n={n['control']}  treatment n={n['treatment']}  "
          f"models={len(models)}\n")

    rows = sorted(((macro(ctrl, s, models), macro(trt, s, models), s) for s in sigs))
    print("Per-bug fix rate (macro-averaged, equal weight per model), "
          "sorted by control:")
    print(f"  {'signature':<26}{'control':>9}{'treatment':>11}{'rescue':>9}")
    for c, t, s in rows:
        print(f"  {s:<26}{c:>8.0f}%{t:>10.0f}%{t - c:>+8.0f}")

    cs = [r[0] for r in rows]
    rescue = [r[1] - r[0] for r in rows]
    print(f"\nSpearman(control fix rate, rescue) = {spearman(cs, rescue):+.2f}")
    print("  (negative => rescue concentrates where control is blindest)\n")

    print("Multi-site worked example (matched 3-site bugs, differ only in field type):")
    for s in sorted({s for m in ctrl_ms for s in ctrl_ms[m]}):
        cff = macro(ctrl_ms, s, models)
        tff = macro(trt_ms, s, models)
        csi = macro(ctrl_sites, s, models)
        tsi = macro(trt_sites, s, models)
        print(f"  {s:<22} control fully-fixed {cff:>3.0f}% (sites {csi:>3.0f}%)  "
              f"->  treatment {tff:>3.0f}% (sites {tsi:>3.0f}%)")
    print("\n  multi_null_3site nulls free-text fields (None->\"\"), no in-code tell;")
    print("  multi_id_str_3site stringifies foreign-key ids used numerically "
          "elsewhere,")
    print("  so control recovers it far more often -- driven only by the tell.")


if __name__ == "__main__":
    main()
