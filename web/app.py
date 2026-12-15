"""Simple website + API that compares serial vs MPI vs Ray.

The page (web/index.html) lets the user pick an equation (pi or the
2D integral), a number of points and a number of workers. The API
then runs the same problem three ways and returns the three answers
so the page can show them side by side:

    serial  in-process, using the project's own serial functions
    mpi     subprocess: mpirun ... src/distributed/pi_mpi.py
            (or pi_integral.py for the integral)
    ray     subprocess: python3 src/distributed/pi_ray.py

Standard library only (http.server) — no Flask/FastAPI, no new
dependencies. Run it from anywhere:

    python3 web/app.py            # then open http://localhost:8000

Inside the Docker cluster, run it on node0 so the MPI row can use
the hostfile and spread across the 3 nodes:

    docker exec -it -u student -w /home/student/work/capstone-pi-v2 node0 bash
    python3 web/app.py

Port comes from the PORT environment variable (default 8000).
"""
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Resolve every path from this file's location, so the server works
# no matter which directory it is started from.
WEB_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = WEB_DIR.parent
INDEX_HTML = WEB_DIR / "index.html"

# Import the project's own serial logic instead of duplicating it.
sys.path.insert(0, str(PROJECT_ROOT / "src" / "serial"))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "distributed"))
from pi_serial import count_hits          # noqa: E402
from pi_integral import local_sum, EXACT as INTEGRAL_EXACT  # noqa: E402

SEED = 42
MIN_POINTS, MAX_POINTS = 1_000, 50_000_000
MIN_WORKERS, MAX_WORKERS = 1, 6
SUBPROCESS_TIMEOUT = 60  # seconds, per method


def run_serial(equation, points):
    """Serial answer, computed in-process with the project's code."""
    start = time.time()
    if equation == "pi":
        hits = count_hits(points, SEED)
        estimate = 4.0 * hits / points
        exact = math.pi
    else:
        estimate = local_sum(points, SEED) / points
        exact = INTEGRAL_EXACT
    seconds = time.time() - start
    return {"method": "serial", "estimate": estimate,
            "error": abs(estimate - exact), "seconds": seconds,
            "note": None}


def parse_output(stdout, equation):
    """Pull estimate / error / elapsed out of a script's stdout."""
    label = "Pi estimate" if equation == "pi" else "Integral estimate"
    estimate = re.search(rf"{label}:\s*([0-9.]+)", stdout)
    error = re.search(r"Absolute error:\s*([0-9.]+)", stdout)
    elapsed = re.search(r"Elapsed time:\s*([0-9.]+)\s*seconds", stdout)
    if not (estimate and error and elapsed):
        return None
    return float(estimate.group(1)), float(error.group(1)), \
        float(elapsed.group(1))


def run_subprocess_method(method, cmd, equation):
    """Run one external method; a failure becomes an error row."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=SUBPROCESS_TIMEOUT,
                              cwd=str(PROJECT_ROOT))
    except FileNotFoundError:
        return {"method": method, "estimate": None, "error": None,
                "seconds": None,
                "note": f"{cmd[0]} not found on this machine"}
    except subprocess.TimeoutExpired:
        return {"method": method, "estimate": None, "error": None,
                "seconds": None,
                "note": f"timed out after {SUBPROCESS_TIMEOUT}s"}
    parsed = parse_output(proc.stdout, equation)
    if parsed is None:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        note = detail[-1] if detail else "no output"
        return {"method": method, "estimate": None, "error": None,
                "seconds": None, "note": note[:200]}
    estimate, error, seconds = parsed
    return {"method": method, "estimate": estimate, "error": error,
            "seconds": seconds, "note": None}


def run_mpi(equation, points, workers):
    script = "pi_mpi.py" if equation == "pi" else "pi_integral.py"
    cmd = ["mpirun"]
    # Cluster layout: hostfile sits next to the project folder
    # (../hostfile from the project root); a hostfile in the project
    # root is the fallback. Only use it inside the Docker cluster
    # (hostname node0/node1/node2) — the same convention as
    # tests/test_correctness.py — because on a plain laptop those
    # hostnames are not real SSH hosts and mpirun would hang.
    if socket.gethostname() in ("node0", "node1", "node2"):
        for candidate in (PROJECT_ROOT.parent / "hostfile",
                          PROJECT_ROOT / "hostfile"):
            if candidate.is_file():
                cmd += ["--hostfile", str(candidate)]
                break
    # Open MPI refuses to run as root / oversubscribed by default;
    # those flags are only needed for root test machines, never on
    # the cluster (student user), so add them conditionally.
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd += ["--allow-run-as-root", "--oversubscribe"]
    cmd += ["-n", str(workers), sys.executable,
            str(PROJECT_ROOT / "src" / "distributed" / script),
            "--points", str(points)]
    return run_subprocess_method("mpi", cmd, equation)


def run_ray(equation, points, workers):
    cmd = [sys.executable,
           str(PROJECT_ROOT / "src" / "distributed" / "pi_ray.py"),
           "--equation", equation,
           "--points", str(points),
           "--workers", str(workers)]
    return run_subprocess_method("ray", cmd, equation)


def solve(equation, points, workers):
    # Run the three methods at the same time so one slow starter
    # (Ray takes a few seconds to boot) does not hold up the page:
    # total wait is the slowest method, not the sum of all three.
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(run_serial, equation, points),
                   pool.submit(run_mpi, equation, points, workers),
                   pool.submit(run_ray, equation, points, workers)]
        results = [future.result() for future in futures]
    serial_seconds = results[0]["seconds"]
    for row in results:
        if row["seconds"]:
            row["speedup"] = serial_seconds / row["seconds"]
        else:
            row["speedup"] = None
    return {"equation": equation, "points": points,
            "workers": workers, "results": results}


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = INDEX_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/health":
            self._send_json({"ok": True})
        else:
            self._send_json({"error": "not found"}, status=404)

    def do_POST(self):
        if self.path != "/api/solve":
            self._send_json({"error": "not found"}, status=404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            equation = data["equation"]
            points = int(data["points"])
            workers = int(data["workers"])
        except (ValueError, KeyError, TypeError):
            self._send_json(
                {"error": "expected JSON {equation, points, workers}"},
                status=400)
            return
        if equation not in ("pi", "integral"):
            self._send_json(
                {"error": "equation must be 'pi' or 'integral'"},
                status=400)
            return
        points = max(MIN_POINTS, min(MAX_POINTS, points))
        workers = max(MIN_WORKERS, min(MAX_WORKERS, workers))
        self._send_json(solve(equation, points, workers))

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(),
                                         fmt % args))


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Monte Carlo comparison site: http://localhost:{port} "
          f"(serial vs MPI vs Ray, Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
