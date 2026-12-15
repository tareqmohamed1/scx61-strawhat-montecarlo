"""Monte Carlo estimation of pi (or the 2D integral) with Ray.

The same split-and-sum idea as the MPI version, expressed with Ray
tasks instead of MPI ranks: the N points are split across `workers`
remote tasks, task i generates its own share (seed = base_seed + i,
the same convention as the MPI ranks), and the partial results are
summed back on the driver. Two equations are supported:

    pi        count points inside the quarter circle, pi ~ 4*hits/N
    integral  average of f(x, y) = x^2 + y^2 over [0,1]x[0,1] (= 2/3)

Usage:
    python3 pi_ray.py --points 10000000 --workers 4
    python3 pi_ray.py --equation integral --points 10000000 --workers 6

By default Ray starts locally with num_cpus=workers. If the
RAY_ADDRESS environment variable is set, it connects to that Ray
cluster instead (for example one started on the Docker nodes).
"""
import argparse
import math
import os
import sys
import time

import numpy as np

CHUNK = 1_000_000  # generate points in chunks so memory stays small
EXACT_INTEGRAL = 2.0 / 3.0  # exact value of ∫∫ (x^2 + y^2) dx dy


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


def local_sum(n_points, seed):
    """Sum of f(x, y) = x^2 + y^2 over n_points random points."""
    rng = np.random.default_rng(seed)
    total = 0.0
    remaining = n_points
    while remaining > 0:
        chunk = min(CHUNK, remaining)
        x = rng.random(chunk)
        y = rng.random(chunk)
        total += float(np.sum(x * x + y * y))
        remaining -= chunk
    return total


def split_points(n_points, workers, index):
    """Share of the points for task `index` (remainder goes to low tasks)."""
    base = n_points // workers
    extra = 1 if index < (n_points % workers) else 0
    return base + extra


def main():
    parser = argparse.ArgumentParser(
        description="Ray Monte Carlo estimation of pi or the 2D integral.")
    parser.add_argument("--equation", choices=["pi", "integral"],
                        default="pi",
                        help="What to estimate: pi or integral (default: pi)")
    parser.add_argument("--points", type=int, default=10_000_000,
                        help="Total number of random points (default: 10000000)")
    parser.add_argument("--workers", type=int, default=4,
                        help="Number of Ray tasks / workers (default: 4)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Base random seed (default: 42)")
    args = parser.parse_args()

    try:
        import ray
    except ImportError:
        print("Error: ray is not installed. Install it with: "
              "pip install ray==2.60.0", file=sys.stderr)
        sys.exit(1)

    @ray.remote
    def pi_task(n_points, seed):
        return count_hits(n_points, seed)

    @ray.remote
    def integral_task(n_points, seed):
        return local_sum(n_points, seed)

    address = os.environ.get("RAY_ADDRESS")
    if address:
        ray.init(address=address, ignore_reinit_error=True,
                 log_to_driver=False)
    else:
        ray.init(ignore_reinit_error=True, num_cpus=args.workers,
                 log_to_driver=False)

    start = time.time()
    if args.equation == "pi":
        refs = [pi_task.remote(split_points(args.points, args.workers, i),
                               args.seed + i)
                for i in range(args.workers)]
        total_hits = sum(ray.get(refs))
        elapsed = time.time() - start
        estimate = 4.0 * total_hits / args.points
        error = abs(estimate - math.pi)
        print("Mode: Ray")
        print(f"Points: {args.points}")
        print(f"Workers: {args.workers}")
        print(f"Hits inside quarter circle: {total_hits}")
        print(f"Pi estimate: {estimate:.6f}")
        print(f"Actual pi: {math.pi:.6f}")
        print(f"Absolute error: {error:.6f}")
        print(f"Elapsed time: {elapsed:.3f} seconds")
    else:
        refs = [integral_task.remote(
                    split_points(args.points, args.workers, i),
                    args.seed + i)
                for i in range(args.workers)]
        grand_total = sum(ray.get(refs))
        elapsed = time.time() - start
        estimate = grand_total / args.points
        error = abs(estimate - EXACT_INTEGRAL)
        print("Mode: Ray")
        print(f"Points: {args.points}")
        print(f"Workers: {args.workers}")
        print(f"Integral estimate: {estimate:.6f}")
        print(f"Exact value (2/3): {EXACT_INTEGRAL:.6f}")
        print(f"Absolute error: {error:.6f}")
        print(f"Elapsed time: {elapsed:.3f} seconds")

    ray.shutdown()


if __name__ == "__main__":
    main()
