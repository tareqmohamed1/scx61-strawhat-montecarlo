# Data

## There is no external dataset

This project does not download any dataset. The program **generates
its own data**: `N` random points in the unit square `[0, 1] x [0, 1]`,
drawn with NumPy's `default_rng(seed)`. The "data" is therefore fully
reproducible from two numbers — the point count and the seed.

Reproduce the sample below with:

```bash
python3 src/serial/pi_serial.py --points 10000 --seed 42
# Pi estimate: 3.148800, Absolute error: 0.007207
# (only 10,000 points, so the error is ~1/sqrt(10000) = 0.01 — normal)
```

## `data/sample/`

A tiny sample so the demo runs offline, well under the 5 MB limit:

| File | What it is |
| --- | --- |
| `points.csv` | 10,000 random points (seed 42): columns `x,y,inside`, where `inside` is 1 when `x^2 + y^2 <= 1` |
| `pi_estimate.txt` | The pi estimate computed from exactly those points |

No licence applies (generated data, no third-party source).
No file in this repo is larger than 5 MB, and no dataset is
committed beyond this sample.
