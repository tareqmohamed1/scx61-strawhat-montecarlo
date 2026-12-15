# Monte Carlo π with MPI — Team StrawHat

**Monte Carlo estimation of π on a 3-node MPI Docker cluster — 2.06× faster on 4 workers at 20M samples (median of 3 runs), verified against a serial baseline.**

Repo: `scx61-strawhat-montecarlo`

---

## 1. Title + one-line pitch

Monte Carlo estimation of π, first serially and then in parallel with
MPI (mpi4py) on a 3-node Docker cluster — plus a 2D Monte Carlo
integral as our extension. Best measured result so far: **2.06×
speedup on 4 workers** (20,000,000 points, median of 3 runs,
measured on the real 3-node Docker cluster on 8 Dec 2026). Scaling
flattens after 4 workers — see section 7 for the honest numbers
and why.

## 2. Team

**Team StrawHat** (قبعة القش) — SCx61 Distributed Computing, Faculty
of Computers and AI (BFCAI), Benha University, Fall 2026.

| Member | GitHub handle |
| --- | --- |
| Tarek Mohamed Ramadan Hamed | tareqmohamed1 |
| AbdulFattah AbdelHamid El Azali | AbdelfatahElazaly |
| Magdy Sayed Ahmed Nawar | magdynowar |
| Mostafa Mahmoud Khalil El Gadawy | elgedawy55mg |
| Mohamed Saber Mohamed | alicromezz135-sys |
| Ahmed Mounir AbdelShafy Ahmed | AHMEDD2006 |

> Tarek (team leader) creates the repo under his account
> (`tareqmohamed1`). Who did what is in
> [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

## 3. Demo

> TODO: demo video link (3–5 minutes, YouTube unlisted or Google
> Drive with "anyone with the link") — to be recorded before
> 14/12/2026 and added here.

The video will show: the problem in one sentence, `docker compose
up` with all 3 nodes alive, the serial run then the MPI run with
matching outputs, the benchmark table and speedup chart, and the
failure from [docs/FAILURE_LOG.md](docs/FAILURE_LOG.md) and its fix.

The comparison website (`web/`) solving the 2D integral with all
three methods on the cluster — serial, MPI and Ray side by side:

![Comparison website — 2D integral, serial vs MPI vs Ray](docs/screenshots/website-integral.png)

![Comparison website — pi, serial vs MPI vs Ray](docs/screenshots/website-pi.png)

More screenshots are in `docs/screenshots/`.

## 4. The problem

Estimating π by Monte Carlo means throwing millions of random points
at a square and counting how many land inside a quarter circle. One
machine does this one point at a time — with tens of millions of
points it gets slow, and adding points only makes it slower. The
points are independent, so the work splits perfectly: give each
process its own share of points, let it count its own hits, and add
the counts up. That is the whole distributed system: no dataset, no
shared files between ranks, just a split and a sum.

### Our extension: 2D Monte Carlo integral estimation

No lab did this. The same Monte Carlo idea estimates a
two-dimensional integral: `∫∫ (x² + y²) dx dy` over `[0,1]×[0,1]`
(exact value `2/3 ≈ 0.6667`) by averaging `f(x, y) = x² + y²` over
random points — serially and with MPI, in one program
(`src/distributed/pi_integral.py`), and with Ray
(`src/distributed/pi_ray.py --equation integral`). Measured on the
real 3-node cluster: **0.666808 with MPI on 6 processes** (error
0.000141) at 10,000,000 points — within 0.0002 of the exact value.

## 5. Architecture

![Architecture](docs/architecture.png)

1. The operator's laptop runs `make` commands; `docker compose`
   starts 3 containers (node0, node1, node2) on one network.
2. The repo itself is bind-mounted at `/home/student/work` on every
   node, so all ranks see the same files.
3. Rank 0 (on node0) splits the N points; each rank generates its
   own share with its own seed (`42 + rank`) and counts its hits.
4. The hit counts come back with one `MPI Reduce (SUM)` to rank 0,
   which prints π, the error and the time.
5. The serial version (`src/serial/pi_serial.py`) is the baseline:
   same input, same seed, one process — everything is compared
   against it.
6. A third implementation uses Ray (`src/distributed/pi_ray.py`):
   the same split-and-sum, expressed as Ray remote tasks instead of
   MPI ranks, for both equations (π and the integral).
7. A simple website (`web/app.py` + `web/index.html`, standard
   library only) ties it together: pick the equation, points and
   workers in the page, and `POST /api/solve` runs serial, MPI and
   Ray and returns the three answers for a side-by-side comparison
   (estimate, error, time, speedup).

## 6. Quick start

Copy-paste, from clone to result:

```bash
git clone https://github.com/tareqmohamed1/scx61-strawhat-montecarlo.git
cd scx61-strawhat-montecarlo
docker compose up -d --build
make run        # serial pi, then MPI pi + integral on 6 processes
make bench      # benchmark: 1, 2, 4, 6 workers x 3 runs (median)
make test       # correctness check: serial vs MPI, prints PASS / FAIL
docker compose down
```

The Ray version and the comparison website:

```bash
python3 src/distributed/pi_ray.py --points 10000000 --workers 4
python3 src/distributed/pi_ray.py --equation integral --points 10000000 --workers 6
python3 web/app.py   # then open http://localhost:8000
```

The website asks for the equation (π or the integral), the points
and the workers, then shows the serial, MPI and Ray answers side by
side. Run it inside node0 so the MPI row spreads across the 3
nodes.

> No Docker? The same scripts run on a plain machine:
> `python3 src/serial/pi_serial.py`,
> `mpiexec -n 4 python3 src/distributed/pi_mpi.py`,
> `python3 tests/test_correctness.py`,
> `bash benchmarks/run_benchmarks.sh` (needs Open MPI + `pip
> install -r requirements.txt` first).

## 7. Results

Benchmark: 20,000,000 points per run, 1 / 2 / 4 / 6 workers × 3
repetitions each, **median** time reported. Measured on 8 Dec 2026
on the team's real 3-node Docker cluster (6 CPUs total). Full raw
data: [benchmarks/results.csv](benchmarks/results.csv).

| Workers | Time (s) | π estimate | Error | Speedup | Efficiency |
| --- | --- | --- | --- | --- | --- |
| serial | 0.418 | 3.141756 | 0.000163 | 1.00× | 1.00 |
| 1 | 0.342 | 3.141756 | 0.000163 | 1.22× | 1.22 |
| 2 | 0.244 | 3.141596 | 0.000003 | 1.71× | 0.86 |
| 4 | 0.203 | 3.141815 | 0.000222 | **2.06×** | 0.51 |
| 6 | 0.208 | 3.141332 | 0.000260 | 2.01× | 0.33 |

![Speedup vs workers](docs/speedup.png)

**Why scaling stops (3 lines):** the π estimate stays correct at
every worker count (error ≤ 0.0003), but the time stops falling
after 4 workers: 6 workers take 0.208 s vs 0.203 s for 4. With only
6 CPUs and 20M points the work per rank gets small, so MPI startup
and communication overhead eats the extra ranks' gain — efficiency
falls from 0.86 (2 workers) to 0.33 (6 workers). The 1-worker
"1.22×" is measurement noise, not a real gain — it runs the same
work as serial.

## 8. Correctness

`tests/test_correctness.py` runs the serial version and the MPI
version (4 processes) on the **same input** — 1,000,000 points,
seed 42 — parses both π estimates out of their output and compares
them. It prints `PASS` or `FAIL`.

Measured on 8 Dec 2026:

```
Serial pi: 3.142436  (error vs math.pi: 0.000843)
MPI pi (4 processes): 3.142212  (error vs math.pi: 0.000619)

|serial - mpi| = 0.000224  (tolerance: 0.01)

PASS: serial and MPI agree within tolerance, both close to math.pi
```

Why a tolerance, not an exact match: serial and MPI do not use the
same random points (serial draws all points from one stream, seed
42; MPI gives each rank its own stream, seed `42 + rank`), so the
two estimates are two different Monte Carlo samples of the same
quantity — they must be close, not identical. With 1,000,000 points
the Monte Carlo error is about `1/√N ≈ 0.001`, so a tolerance of
0.01 is generous but still catches a real bug (a wrong split, a
lost Reduce, a broken seed would move the answer by far more).

## 9. What broke and how we fixed it

On 4 Dec 2026 the Docker image build failed twice at the last step:
`apt-get install` could not resolve `deb.debian.org` even though
`apt-get update` had worked minutes earlier. Root cause: flaky DNS
inside the Docker containers. Fix: `/etc/resolv.conf` with Docker's
embedded DNS (`127.0.0.11`) **first** and Google DNS (`8.8.8.8`)
second on all three nodes — `8.8.8.8` alone broke node-to-node SSH.
Verified: Ray 2.60.0 installed on all 3 nodes, cluster up with
3 nodes / 6.0 CPUs. Full report:
[docs/FAILURE_LOG.md](docs/FAILURE_LOG.md).

## 10. Limitations and next steps

- **These benchmark numbers are from the team's real 3-node Docker
  cluster (6 CPUs), measured 8 Dec 2026.** Scaling flattens after
  4 workers (6 workers ≈ 4 workers) because the work per rank gets
  small and MPI overhead dominates — see section 7.
- **Monte Carlo error shrinks slowly:** error ≈ `1/√N`, so 100×
  more points only buys 10× less error. 1M points gives error
  ~0.001; that is the method, not a bug.
- **No fault tolerance yet:** if a worker dies mid-run, the whole
  `mpirun` fails — there is no retry, checkpointing, or rank
  replacement. A kill-a-worker test is a possible next step.
- **One Reduce point:** all hit counts funnel through rank 0; for
  this tiny message that is fine, but it is the single
  communication bottleneck by design.
- **No real dataset:** the points are generated, not downloaded —
  honest for this problem (there is no dataset to fetch), and
  `data/sample/` documents it.
- Next steps: record the demo video, write `docs/slides.pdf`,
  fresh-clone test on another laptop, tag `v1.0`.

## 11. Tech stack with versions

| Tool | Version used here |
| --- | --- |
| Python | 3.12.3 (test VM) / 3.11 (Debian bookworm image) |
| Open MPI (`mpiexec` / `mpirun`) | 4.1.6 (test VM) / 4.1.4 (apt in the image) |
| mpi4py | 4.1.2 (test VM, pinned in `requirements.txt`) / 3.1.4 (apt in the image) |
| Ray | 2.60.0 (installed on the 3 cluster nodes, pinned in `requirements.txt`) |
| NumPy | 1.26.4 (test VM, pinned) / 1.24.2 (apt in the image) |
| matplotlib (charts only) | 3.6.3 |
| Docker + Docker Compose | cluster: 3 containers (node0/node1/node2), network `clusternet` |

The code only uses basic MPI calls (`COMM_WORLD`, `Reduce SUM`),
so it runs identically on the pip versions and on the apt versions
inside the image.

## 12. Acknowledgements

- SCx61 Distributed Computing course, Faculty of Computers and AI,
  Benha University — the course cluster (Week 1/2/5 labs) is the
  base of the `Dockerfile` and `docker-compose.yml` in this repo.
- The course instructor and TA.
- @Nourhan's guide "SCx61 Capstone — Final Deliverables &
  Structure" (27 Nov 2026) for the repo structure, the 12 README
  sections, and the E1–E5 evidence list this repo follows.
- No dataset credits: the data is generated by the programs
  themselves (see [data/README.md](data/README.md)).
- Presentation slides (docs/slides.pdf) prepared by Ahmed Mounir AbdelShafy Ahmed


---

> TODO (before 14/12/2026, 11:59 PM): demo video link (section 3),
> `docs/slides.pdf`, LinkedIn post link (due by 26/12/2026),
> fresh-clone test on another laptop, tag `v1.0`.
