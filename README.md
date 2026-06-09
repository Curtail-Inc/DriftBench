# DriftBench — Behavioral Regression Benchmark for AI-Generated Code

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.20117423.svg)](https://doi.org/10.5281/zenodo.20117423)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

DriftBench is a benchmark suite for evaluating tools and AI agents that detect
silent behavioral regressions between two versions of an HTTP service.

It comprises **18 single-site** and **3 multi-site bug definitions**, with full
v1 and v2 source trees (a 300,000-line Python codebase containing a Flask-based
TaskBoard API plus 1,090 padding extension modules) and a differential-testing
harness that records HTTP traffic against v1 and replays it against v2.

DriftBench was constructed for the companion paper *Network Comparison
Application Security Testing (NCAST) for AI-Generated Code: A 17-Model,
6-Provider Evaluation* (Curtail, Inc., 2026), in which AI coding agents are
scored on whether they correctly fix the 21 planted defects in v2.

## Contents

| Path | Description |
|---|---|
| `predicates/bug_signatures.py` | 18 single-site + 3 multi-site bug predicates. Each predicate is a Python function that takes a delta record and returns `True` if it matches that bug class. |
| `source_v1/` | Clean reference source tree (8 application `.py` files + 1,090 padding extensions). The "correct" behavior. |
| `source_v2/` | Source tree with planted defects applied. Both functional-test suites pass; the defects are silent regressions revealed only by behavioral comparison. |
| `replay_corpus/record_deltas.py` | Differential-testing harness: hits v1 and v2 at a fixed set of endpoints, emits structured delta records. |
| `replay_corpus/deltas.txt` | Sample captured deltas between unpatched v1 and v2. |
| `trials/` | Per-trial JSONs from the v5 paper's 17-model evaluation lineup (Anthropic, OpenAI, Google, xAI, Alibaba Qwen, DeepSeek), blind agent mode. v1.1 adds `trials/driftbench_agent_ablation_blind/` and `trials/driftbench_agent_ablation_codex_blind/` containing the full n=30 four-arm length-matched ablation corpus on five frontier subscription cells (600 trials). v1.2 adds cross-lab follow-on cells (`driftbench_agent_openrouter_blind/`, `driftbench_agent_kimi_native_blind/`, `driftbench_agent_devstral_native_blind/`, and GLM-5.1 trials in `driftbench_agent_blind/`) plus the Opus 4.8 ablation cell. |
| `scripts/` | Analysis scripts that materialize the paper's headline numbers from the trial corpus. `analyze_v5_3_ablation.py` is the v5.3+v5.4 n=10 ablation analyzer; `analyze_v5_5_n30_extension.py` (added v1.1) is the n=30 robustness-extension analyzer with `--n` flag to reproduce either corpus. `analyze_reference_relativity.py` (added v1.2) shows that the behavioral-diff rescue concentrates on bugs whose wrongness is not in the candidate source — Spearman ≈ −0.6 between per-bug control fix rate and rescue, with a matched multi-site worked example. |
| `harness/` | Reference agent-harness implementations for each of the six providers tested. |
| `requirements.txt`, `build.sh` | Pinned Python environment and reproducer script. |

## Quickstart

```bash
# 1. Create a virtualenv and install deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Start v1 (reference) and v2 (with planted bugs) servers
PORT=7800 python3 source_v1/app.py &
PORT=7801 python3 source_v2/app.py &

# 3. Record the deltas (~5 seconds against the 50-endpoint corpus)
python3 replay_corpus/record_deltas.py

# 4. Reproduce the paper's headline analyses
./build.sh
```

See `harness/` for reference implementations of how to run AI agents against
DriftBench. The companion paper §7 describes the agent-mode evaluation protocol
in full.

## Citation

If you use DriftBench in academic work, please cite the companion paper:

```bibtex
@article{driftbench2026,
  title={Network Comparison Application Security Testing ({NCAST}) for
         {AI}-Generated Code: A 17-Model, 6-Provider Evaluation},
  author={Lister Aley, Skyler and Ross, Robert F. and Huerta, Frank
          and Zafar, Qasim and Anderson, Matthew},
  year={2026},
  publisher={Curtail, Inc.}
}
```

See `CITATION.cff` for the structured citation file.

## License

MIT. See `LICENSE`.

## Version

`driftbench-v1.4`, released 2026-06.

- **v1.4** — completes the Zhipu GLM-5.1 cross-lab cell to n=30 per arm,
  matching the trial count used for the other cross-lab cells. v1.2 shipped
  GLM-5.1 at n=16 because a provider-side rolling quota capped the run; the
  remaining trials (control and treatment, 17–30) were collected on 2026-06-08
  across several quota windows and are appended here — the original sixteen
  trials are unchanged. GLM-5.1 at n=30: control 4.50 → treatment 17.63 bugs
  fixed (+13.13; Mann–Whitney U=900, p=4.5e-12, rank-biserial +1.000).
- **v1.3** — re-measures the DeepSeek V4 Flash **control** cell at n=5 after one
  of the original n=3 control trials was found to carry a provider-side
  `is_error` flag (an OpenRouter→SiliconFlow HTTP 400 whose partial patch was
  scored regardless), which had inflated the control mean (control 3.0→3.8,
  improvement +133%→+84%). The clean n=5 control replaces the contaminated n=3,
  and the swap also drops an incidental OpenRouter request-id string that the
  errored trial's log had carried.
- **v1.2** — extends the trial corpus with cross-lab follow-on cells (Zhipu
  GLM-5.1, Moonshot Kimi K2.6, MiniMax M2.5, StepFun 3.7-flash, ByteDance
  Seed-2.0-Lite, Mistral Devstral 2) and the Opus 4.8 four-arm ablation cell;
  adds `scripts/analyze_reference_relativity.py`; tightens the v1.1
  session-metadata scrub on a handful of transcripts.
- **v1.1** — added the n=30 four-arm length-matched ablation corpus and a
  session-metadata scrub.
- **v1.0** — initial release.

## Related work

DriftBench is methodologically related to AutoPatchBench (Meta AI, April 2025),
which uses LLDB crash-signature comparison as a differential oracle for
LLM-generated C/C++ patches. AutoPatchBench and DriftBench share the
meta-pattern of differential testing as ground truth for LLM-generated code,
but cover disjoint defect surfaces (memory safety vs. HTTP behavioral
regressions). See §11.7 of the companion paper for the cross-benchmark
discussion.

## Contact

For questions, issues, or contributions, please open an issue on this repo or
email **info@curtail.com**.
