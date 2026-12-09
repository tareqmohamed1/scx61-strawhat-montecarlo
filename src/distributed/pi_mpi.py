
"""Monte Carlo estimation of pi with MPI (mpi4py).
#Abdelfatah_Elazaly
Rank 0 splits the N points across all ranks. Every rank generates its
own share of random points (seed = base_seed + rank, so each rank gets a
different random stream), counts how many of its points fall inside the
quarter circle, and the counts are combined on rank 0 with MPI Reduce
(SUM). Rank 0 then prints the pi estimate, exactly like the serial
version, so the two can be compared directly.

Usage:
    mpiexec -n 4 python3 pi_mpi.py --points 1000000
    mpiexec -n 6 python3 pi_mpi.py --points 5000000 --seed 7
"""
import argparse
import math
import time

import numpy as np
from mpi4py import MPI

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


def split_points(n_points, size, rank):
    """Share of the points for this rank (remainder goes to low ranks)."""
    base = n_points // size
    extra = 1 if rank < (n_points % size) else 0
    return base + extra


def main():
    parser = argparse.ArgumentParser(
        description="MPI Monte Carlo estimation of pi.")
    parser.add_argument("--points", type=int, default=1_000_000,
                        help="Total number of random points (default: 1000000)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Base random seed (default: 42)")
    args = parser.parse_args()

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    local_n = split_points(args.points, size, rank)

    start = time.time()
    local_hits = count_hits(local_n, args.seed + rank)
    total_hits = comm.reduce(local_hits, op=MPI.SUM, root=0)
    elapsed = time.time() - start

    if rank == 0:
        pi_est = 4.0 * total_hits / args.points
        error = abs(pi_est - math.pi)
        print(f"Points: {args.points}")
        print(f"Processes: {size}")
        print(f"Hits inside quarter circle: {total_hits}")
        print(f"Pi estimate: {pi_est:.6f}")
        print(f"Actual pi: {math.pi:.6f}")
        print(f"Absolute error: {error:.6f}")
        print(f"Elapsed time: {elapsed:.3f} seconds")


if __name__ == "__main__":
    main()
