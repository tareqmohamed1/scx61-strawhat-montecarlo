#!/usr/bin/env bash
# Benchmark runner (evidence E3): 1, 2, 4, 6 workers x 3 runs each.
# The median time of each configuration is written to
# benchmarks/results.csv. Run from anywhere:
#     bash benchmarks/run_benchmarks.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python3 benchmarks/benchmark.py "$@"
