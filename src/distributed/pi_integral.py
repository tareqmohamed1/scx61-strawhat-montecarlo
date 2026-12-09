# Mostafa Mahmoud Khalil El Gadawy — 2D integral
"""Estimate a 2D integral with Monte Carlo, serial or MPI.

Integral:  I = ∫∫ (x^2 + y^2) dx dy  over [0, 1] x [0, 1].

Exact value: ∫∫ x^2 dx dy = 1/3 and ∫∫ y^2 dx dy = 1/3, so I = 2/3.
Monte Carlo idea: the average of f(x, y) over N random points in the
square is an estimate of the integral (the square has area 1).

The same program runs both ways:
    python3 pi_integral.py                 # serial
    mpiexec -n 4 python3 pi_integral.py    # MPI, points split across ranks

When started under mpiexec with more than one process it uses MPI
automatically (each rank averages its own share, then MPI Reduce SUM
combines the partial sums on rank 0). Otherwise it just runs serially.
"""
import argparse
import time

import numpy as np

CHUNK = 1_000_000  # generate points in chunks so memory stays small
EXACT = 2.0 / 3.0  # exact value of the integral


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


def split_points(n_points, size, rank):
    """Share of the points for this rank (remainder goes to low ranks)."""
    base = n_points // size
    extra = 1 if rank < (n_points % size) else 0
    return base + extra


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo estimation of ∫∫ (x^2 + y^2) dx dy over [0,1]x[0,1].")
    parser.add_argument("--points", type=int, default=1_000_000,
                        help="Number of random points (default: 1000000)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Base random seed (default: 42)")
    args = parser.parse_args()

    # Use MPI only when the program was started with more than 1 process.
    use_mpi = False
    comm = None
    rank, size = 0, 1
    try:
        from mpi4py import MPI
        comm = MPI.COMM_WORLD
        size = comm.Get_size()
        rank = comm.Get_rank()
        use_mpi = size > 1
    except Exception:
        pass  # mpi4py missing: fall back to serial

    start = time.time()
    if use_mpi:
        local_n = split_points(args.points, size, rank)
        local_total = local_sum(local_n, args.seed + rank)
        grand_total = comm.reduce(local_total, op=MPI.SUM, root=0)
    else:
        grand_total = local_sum(args.points, args.seed)
    elapsed = time.time() - start

    if rank == 0:
        estimate = grand_total / args.points
        error = abs(estimate - EXACT)
        mode = f"MPI ({size} processes)" if use_mpi else "serial"
        print(f"Mode: {mode}")
        print(f"Points: {args.points}")
        print(f"Integral estimate: {estimate:.6f}")
        print(f"Exact value (2/3): {EXACT:.6f}")
        print(f"Absolute error: {error:.6f}")
        print(f"Elapsed time: {elapsed:.3f} seconds")


if __name__ == "__main__":
    main()
