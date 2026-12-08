"""Serial Monte Carlo estimation of pi.

Idea: throw N random points into the unit square [0, 1] x [0, 1].
The fraction of points that fall inside the quarter circle
x^2 + y^2 <= 1 is:

    (area of quarter circle) / (area of square) = (pi / 4) / 1 = pi / 4

so pi is about 4 * hits / N. The more points, the closer the estimate.

Usage:
    python3 pi_serial.py --points 1000000
    python3 pi_serial.py --points 5000000 --seed 7
"""
import argparse
import math
import time

import numpy as np

CHUNK = 1_000_000  # generate points in chunks so memory stays small


def count_hits(n_points, seed):
    """Count how many of n_points random points land inside the circle."""
    rng = np.random.default_rng(seed)
    hits = 0
    remaining = n_points
    while remaining > 0:
        chunk = min(CHUNK, remaining)
        x = rng.random(chunk)
        y = rng.random(chunk)
        hits += int(np.count_nonzero(x * x + y * y <= 1.0))
        remaining -= chunk
    return hits


def main():
    parser = argparse.ArgumentParser(
        description="Serial Monte Carlo estimation of pi.")
    parser.add_argument("--points", type=int, default=1_000_000,
                        help="Number of random points (default: 1000000)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Random seed (default: 42)")
    args = parser.parse_args()

    start = time.time()
    hits = count_hits(args.points, args.seed)
    elapsed = time.time() - start

    pi_est = 4.0 * hits / args.points
    error = abs(pi_est - math.pi)

    print(f"Points: {args.points}")
    print(f"Hits inside quarter circle: {hits}")
    print(f"Pi estimate: {pi_est:.6f}")
    print(f"Actual pi: {math.pi:.6f}")
    print(f"Absolute error: {error:.6f}")
    print(f"Elapsed time: {elapsed:.3f} seconds")


if __name__ == "__main__":
    main()
