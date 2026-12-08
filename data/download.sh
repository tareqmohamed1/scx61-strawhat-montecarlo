#!/usr/bin/env bash
# Data download script (evidence: data/download.sh).
#
# This project has NO external dataset to download — the Monte Carlo
# program generates its own points (see data/README.md). This script
# therefore does nothing but make sure data/sample/ exists, so the
# "get the data" step of the guide still has a command to run.
set -euo pipefail
cd "$(dirname "$0")"

if [ -d sample ] && [ -f sample/points.csv ]; then
    echo "No download needed: this project generates its own data."
    echo "Sample already present: data/sample/points.csv"
else
    echo "No download needed: this project generates its own data."
    mkdir -p sample
    echo "Created data/sample/ (empty — regenerate the sample with:"
    echo "  python3 src/serial/pi_serial.py --points 10000 --seed 42)"
fi
