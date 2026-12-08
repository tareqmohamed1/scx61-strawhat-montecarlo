# Failure log — evidence E5

One real failure we hit, written as a debugging report (template from
the capstone guide).

## Failure: Docker image build fails at the last step — apt cannot resolve deb.debian.org

- **Symptom**: On 4 Dec 2026, building the course cluster image (Week 5
  Dockerfile: the last step, `apt-get install python3-pip` then
  `pip install ray==2.60.0`) failed **twice, identically, at the last
  step**, with exit code 2. The exact error lines were:

  ```
  Could not resolve 'deb.debian.org'
  ```

  and from pip:

  ```
  Temporary failure in name resolution
  ```

  The confusing part: `apt-get update` had succeeded **minutes
  earlier** in the same build, so the package lists were already there
  — only the install step failed.

- **Hypotheses**: (1) no internet at all on the machine; (2) the Debian
  mirror `deb.debian.org` was down; (3) DNS resolution is flaky
  **inside the Docker containers** (the host is fine, the containers
  sometimes cannot resolve names).

- **Tests**:
  - Host internet worked fine (the browser and normal downloads were
    unaffected) — hypothesis (1) rejected.
  - `apt-get update` run **inside** a running container (node0) fetched
    9425 kB in 25 s — so the network path worked, just intermittently.
    That rules out a dead mirror (2): a dead mirror would fail every
    time, not sometimes.
  - The same build step failed twice in a row with the identical
    "Could not resolve" error, while `apt-get update` had worked
    minutes before — the pattern fits (3): DNS inside the containers
    works sometimes and fails sometimes.

- **Root cause**: Flaky DNS inside Docker containers. The containers
  were using Docker's embedded DNS, which intermittently failed to
  resolve external names such as `deb.debian.org`, even though the
  host's own network was fine.

- **Fix**: The smallest change that worked was editing
  `/etc/resolv.conf` **inside each running container** (node0, node1,
  node2). The first attempt — `nameserver 8.8.8.8` alone — fixed
  external downloads but **broke Docker's internal name resolution**:

  ```
  ssh: Could not resolve hostname node1: Name or service not known
  ```

  So the final fix was two lines, in this order, on all three nodes:

  ```
  nameserver 127.0.0.11   # Docker embedded DNS first: resolves node0/node1/node2
  nameserver 8.8.8.8      # Google DNS second: resolves external names
  ```

  Lesson for this capstone: if `docker compose build` ever fails with
  "Could not resolve", check container DNS first — and never put
  `8.8.8.8` alone in `resolv.conf`, or the nodes stop finding each
  other. Note the fix is ephemeral: it lives in the running
  containers, not in the image, and disappears if the containers are
  recreated.

- **Verification**: After the fix, Ray 2.60.0 installed successfully on
  all three nodes (`pip install ray==2.60.0` completed), and the
  cluster came up: `ray_up.sh` showed **3 nodes, 0.0/6.0 CPU** — the
  cluster was alive and the Week 5 lab ran on it.

- **AI use**: We asked Muse to diagnose the build failure from the
  error output. It proposed the DNS explanation and the
  `/etc/resolv.conf` fix (including the `127.0.0.11` first /
  `8.8.8.8` second ordering after the first attempt broke node
  resolution). We verified it ourselves: the packages installed and
  the cluster started. The AI did not run the fix — we applied it
  in the containers and checked the result.
