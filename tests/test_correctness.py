"""Correctness check (evidence E2): serial vs MPI must agree.

Runs the serial Monte Carlo pi (src/serial/pi_serial.py) and the MPI
version (src/distributed/pi_mpi.py) on the SAME input — 1,000,000
points, seed 42 — as subprocesses, parses both pi estimates out of
their printed output, and compares them.

Prints PASS or FAIL and exits 0 on PASS, 1 on FAIL.

Why a tolerance, not an exact match: the serial version and the MPI
version do NOT use the same random points. The serial run draws all
1,000,000 points from one stream (seed 42); the MPI run splits the
points across 4 ranks, each with its own stream (seed 42 + rank).
So the two estimates are two different Monte Carlo samples of the
same quantity — they must be CLOSE, not identical. With 1,000,000
points the Monte Carlo error is about 1/sqrt(N) ~ 0.001, so a
tolerance of 0.01 (ten times the expected error) is generous but
still catches a real bug (a wrong split, a lost Reduce, a broken
seed would move the answer by much more than 0.01).

Usage:
    python3 tests/test_correctness.py
    python3 tests/test_correctness.py --points 1000000
"""
import argparse
import math
import os
import re
import socket
import subprocess
import sys

PI_RE = re.compile(r"Pi estimate:\s*([0-9.]+)")

# Tolerance for |serial - mpi| and for |each - math.pi|.
# See the module docstring for why this is a tolerance, not ==.
TOLERANCE = 0.01


def repo_root():
    """Repo root = parent of the tests/ folder this file lives in."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mpi_prefix(root):
    """mpiexec command for this machine.

    Inside the Docker cluster (this machine's hostname is node0,
    node1 or node2), spread the ranks over all 3 nodes using the
    repo's hostfile. On a plain machine the hostfile must NOT be
    used — node0/node1/node2 are not real SSH hosts there, and
    mpiexec would fail trying to reach them. Root needs the extra
    flags to run MPI.
    """
    cmd = ["mpiexec"]
    hostfile = os.path.join(root, "hostfile")
    if os.path.exists(hostfile) and socket.gethostname() in (
            "node0", "node1", "node2"):
        cmd += ["--hostfile", hostfile]
    if os.geteuid() == 0:
        cmd += ["--oversubscribe", "--allow-run-as-root"]
    return cmd


def run(cmd):
    """Run a command, return its stdout (stop with FAIL on failure)."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("FAIL: command failed:", " ".join(cmd))
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        sys.exit(1)
    return result.stdout


def parse_pi(output):
    """Pull the pi estimate out of a program's printed output."""
    match = PI_RE.search(output)
    if not match:
        print("FAIL: could not find 'Pi estimate:' in output:")
        print(output)
        sys.exit(1)
    return float(match.group(1))


def main():
    parser = argparse.ArgumentParser(
        description="Correctness check: serial vs MPI Monte Carlo pi.")
    parser.add_argument("--points", type=int, default=1_000_000,
                        help="Number of points for both runs (default: 1000000)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Base random seed (default: 42)")
    args = parser.parse_args()

    root = repo_root()
    serial_py = os.path.join(root, "src", "serial", "pi_serial.py")
    mpi_py = os.path.join(root, "src", "distributed", "pi_mpi.py")

    print(f"Correctness check: {args.points} points, seed {args.seed}\n")

    serial_out = run([sys.executable, serial_py,
                      "--points", str(args.points),
                      "--seed", str(args.seed)])
    serial_pi = parse_pi(serial_out)
    print(f"Serial pi: {serial_pi:.6f}  (error vs math.pi: "
          f"{abs(serial_pi - math.pi):.6f})")

    mpi_out = run(mpi_prefix(root) + ["-n", "4", sys.executable, mpi_py,
                  "--points", str(args.points),
                  "--seed", str(args.seed)])
    mpi_pi = parse_pi(mpi_out)
    print(f"MPI pi (4 processes): {mpi_pi:.6f}  (error vs math.pi: "
          f"{abs(mpi_pi - math.pi):.6f})")

    diff = abs(serial_pi - mpi_pi)
    print(f"\n|serial - mpi| = {diff:.6f}  (tolerance: {TOLERANCE})")
    print(f"math.pi        = {math.pi:.6f}")

    ok = (diff < TOLERANCE
          and abs(serial_pi - math.pi) < TOLERANCE
          and abs(mpi_pi - math.pi) < TOLERANCE)

    if ok:
        print("\nPASS: serial and MPI agree within tolerance, "
              "both close to math.pi")
    else:
        print("\nFAIL: serial and MPI disagree, or one of them is "
              "far from math.pi")
        sys.exit(1)


if __name__ == "__main__":
    main()
