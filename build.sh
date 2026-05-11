#!/bin/bash
# ABOUTME: Reproducer for DriftBench analysis figures and headline numbers.
# ABOUTME: Assumes Python 3.11+ and a venv with requirements.txt installed.

set -euo pipefail
cd "$(dirname "$0")"

python3 scripts/analyze_significance.py
python3 scripts/analyze_trial_overlap.py
python3 scripts/analyze_bug_difficulty.py
python3 scripts/regenerate_figures.py
