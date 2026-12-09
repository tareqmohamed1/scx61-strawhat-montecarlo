"""Benchmark (evidence E3): serial vs MPI Monte Carlo pi, median of 3.

Runs the serial version and the MPI version with 1, 2, 4 and 6
workers, 3 repetitions each, and reports the MEDIAN time of each
configuration (the median ignores one slow outlier run, which is
common on a shared machine). Writes benchmarks/results.csv with:

    workers,time_s,pi_estimate,error,speedup,efficiency

Speedup = T(serial median) / T(workers median).
Efficiency = speedup / workers.

Usage:
    python3 benchmarks/benchmark.py
    python3 benchmarks/benchmark.py --points 20000000
    bash benchmarks/run_benchmarks.sh
"""
import argparse
import csv
import os
import re
import socket
import statistics
import subprocess
import sys

DEFAULT_POINTS = 20_000_000
SEED = 42
PROCESSES = [1, 2, 4, 6]
REPETITIONS = 3

TIME_RE = re.compile(r"Elapsed time:\s*([0-9.]+)")
PI_RE = re.compile(r"Pi estimate:\s*([0-9.]+)")
ERR_RE = re.compile(r"Absolute error:\s*([0-9.]+)")


def repo_root():
    """Repo root = parent of the benchmarks/ folder this file lives in."""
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
    """Run a command and return its stdout (stop on failure)."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("Command failed:", " ".join(cmd))
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        sys.exit(1)
    return result.stdout


def parse(output):
    """Pull time, pi estimate and error out of a program's output."""
    time_s = float(TIME_RE.search(output).group(1))
    pi_est = float(PI_RE.search(output).group(1))
    error = float(ERR_RE.search(output).group(1))
    return time_s, pi_est, error


def main():
    parser = argparse.ArgumentParser(
        description="Benchmark serial vs MPI Monte Carlo pi (median of 3).")
    parser.add_argument("--points", type=int, default=DEFAULT_POINTS,
                        help=f"Number of points per run (default: {DEFAULT_POINTS})")
    args = parser.parse_args()

    root = repo_root()
    serial_py = os.path.join(root, "src", "serial", "pi_serial.py")
    mpi_py = os.path.join(root, "src", "distributed", "pi_mpi.py")

    print(f"Benchmarking with {args.points} points per run, "
          f"{REPETITIONS} repetitions each (median reported)...\n")

    # Serial baseline: 3 runs, median time.
    serial_times, serial_pis, serial_errs = [], [], []
    for _ in range(REPETITIONS):
        out = run([sys.executable, serial_py,
                   "--points", str(args.points), "--seed", str(SEED)])
        t, pi_est, err = parse(out)
        serial_times.append(t)
        serial_pis.append(pi_est)
        serial_errs.append(err)
    serial_time = statistics.median(serial_times)
    serial_pi = statistics.median(serial_pis)
    serial_err = statistics.median(serial_errs)

    rows = [{"workers": "serial", "time_s": serial_time,
             "pi_estimate": serial_pi, "error": serial_err,
             "speedup": 1.0, "efficiency": 1.0}]

    for p in PROCESSES:
        times, pis, errs = [], [], []
        for _ in range(REPETITIONS):
            cmd = (mpi_prefix(root) + ["-n", str(p), sys.executable,
                   mpi_py, "--points", str(args.points),
                   "--seed", str(SEED)])
            out = run(cmd)
            t, pi_est, err = parse(out)
            times.append(t)
            pis.append(pi_est)
            errs.append(err)
        med_time = statistics.median(times)
        rows.append({"workers": p, "time_s": med_time,
                     "pi_estimate": statistics.median(pis),
                     "error": statistics.median(errs),
                     "speedup": serial_time / med_time,
                     "efficiency": serial_time / med_time / p})

    print(f"{'Workers':>10} {'Time (s)':>10} {'Pi estimate':>12} "
          f"{'Error':>10} {'Speedup':>8} {'Efficiency':>10}")
    for row in rows:
        label = str(row["workers"])
        print(f"{label:>10} {row['time_s']:>10.3f} {row['pi_estimate']:>12.6f} "
              f"{row['error']:>10.6f} {row['speedup']:>8.2f}x "
              f"{row['efficiency']:>10.2f}")

    csv_path = os.path.join(root, "benchmarks", "results.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["workers", "time_s", "pi_estimate",
                           "error", "speedup", "efficiency"])
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "workers": row["workers"],
                "time_s": f"{row['time_s']:.3f}",
                "pi_estimate": f"{row['pi_estimate']:.6f}",
                "error": f"{row['error']:.6f}",
                "speedup": f"{row['speedup']:.2f}",
                "efficiency": f"{row['efficiency']:.2f}",
            })
    print(f"\nResults written to {csv_path}")


if __name__ == "__main__":
    main()
    #Magdy Nowar

