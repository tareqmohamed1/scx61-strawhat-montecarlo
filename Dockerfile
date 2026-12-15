# SCx61 Capstone — Monte Carlo pi with MPI: cluster node image
#
# Adapted from the course cluster image (SCx61 Week 2 / Week 5,
# lab/source_code/Dockerfile). One image, reused for node0 / node1 /
# node2 — each container becomes a different "machine" only because
# Compose gives it a different service name / hostname.
#
# Installs:
#   - openssh-server / openssh-client : container-to-container SSH
#     (mpirun's launch transport)
#   - python3, python3-pip            : the runtime + pip
#   - openmpi-bin, libopenmpi-dev     : mpirun/mpiexec + headers
#   - python3-numpy, python3-mpi4py   : installed via apt so mpi4py
#     links against the EXACT SAME Open MPI build Debian ships
#     (no separate compile step on any node)
#   - iputils-ping, iproute2, net-tools, procps : diagnostics +
#     the healthcheck's `pgrep`
#
# Differences from the course image:
#   - Ray 2.60.0 is pip-installed (see below): the project ships
#     three implementations of the same Monte Carlo problems —
#     serial, MPI and Ray — plus a small comparison website
#     (web/app.py) that runs all three and tabulates the results.
#     Ray runs in local mode on node0; MPI is the one that spans
#     the three nodes.
#   - The repo itself is bind-mounted at /home/student/work, so the
#     code mpirun runs is the same file on every node.
#
# Verified versions actually installed on this image (Debian
# bookworm-slim, amd64): openmpi-bin 4.1.4, python3-mpi4py 3.1.4,
# python3-numpy 1.24.2 (see the course Week 2 testing log). The
# pinned pip versions in requirements.txt (numpy==1.26.4,
# mpi4py==4.1.2) are the versions used for local runs on the test
# machine (Python 3.12, Open MPI 4.1.6) — not the ones inside this
# image. The code only uses basic MPI calls, so it runs identically
# on both.

FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-server \
        openssh-client \
        python3 \
        python3-pip \
        openmpi-bin \
        libopenmpi-dev \
        python3-numpy \
        python3-mpi4py \
        iputils-ping \
        iproute2 \
        net-tools \
        procps \
        sudo \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /var/run/sshd

# Ray for the third implementation (src/distributed/pi_ray.py) and
# the comparison website. Pinned to the version in
# requirements.txt; installed into the image so a fresh clone gets
# it without any manual step inside the containers.
RUN pip install --break-system-packages --no-cache-dir ray==2.60.0

# Non-root user all work happens as. Password login is disabled
# everywhere (key-only SSH). Open MPI refuses to run as root without
# an explicit override flag, so `student` is the account mpirun runs
# as; root only exists for the entrypoint's ownership fixup.
RUN useradd -m -s /bin/bash student \
    && echo "student ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/student \
    && mkdir -p /home/student/.ssh \
    && chmod 700 /home/student/.ssh

# Generate ONE shared keypair at build time and trust it against
# itself. All three nodes are built from this same image, so every
# node holds the same private key AND the same public key in its own
# authorized_keys — node0 can SSH to node1, node1 to node2, etc.,
# with no password and no per-node key exchange. This is what
# mpirun's launch tree needs.
RUN ssh-keygen -t ed25519 -N "" -f /home/student/.ssh/id_ed25519 -C "scx61-strawhat-montecarlo-cluster" \
    && cat /home/student/.ssh/id_ed25519.pub >> /home/student/.ssh/authorized_keys \
    && chmod 600 /home/student/.ssh/authorized_keys /home/student/.ssh/id_ed25519 \
    && chmod 644 /home/student/.ssh/id_ed25519.pub \
    && chown -R student:student /home/student/.ssh

# Skip host-key confirmation prompts between OUR OWN cluster nodes
# only (fine for a disposable teaching cluster; never do this
# against a real/untrusted host).
RUN printf 'Host node0 node1 node2\n\tStrictHostKeyChecking no\n\tUserKnownHostsFile /dev/null\n\tLogLevel ERROR\n' \
    > /home/student/.ssh/config \
    && chmod 600 /home/student/.ssh/config \
    && chown student:student /home/student/.ssh/config

# Mirror the same SSH identity/config/trust for root, so
# `docker compose exec node0 ssh node1` also works.
RUN mkdir -p /root/.ssh \
    && cp /home/student/.ssh/id_ed25519 /home/student/.ssh/id_ed25519.pub /root/.ssh/ \
    && cp /home/student/.ssh/id_ed25519.pub /root/.ssh/authorized_keys \
    && cp /home/student/.ssh/config /root/.ssh/config \
    && chmod 700 /root/.ssh \
    && chmod 600 /root/.ssh/id_ed25519 /root/.ssh/config /root/.ssh/authorized_keys \
    && chmod 644 /root/.ssh/id_ed25519.pub

# sshd needs its own host keys.
RUN ssh-keygen -A

EXPOSE 22

# Shared working directory: the repo itself, bind-mounted by
# docker-compose.yml at the SAME path on every node. mpirun executes
# the SAME script path on every rank it launches — if this directory
# (or its contents) differed between nodes, ranks on node1/node2
# would fail to find the script node0 tells them to run.
RUN mkdir -p /home/student/work && chown student:student /home/student/work

# entrypoint.sh runs as root on EVERY container start, before sshd
# takes over as PID 1, and re-chowns the mounted directory to
# `student:student`. A bind mount's ownership comes from the HOST
# side, not from the image, so without this the mount could be
# unwritable by `student`. The chown is non-fatal: if a Docker
# Desktop backend refuses it, the container still starts sshd.
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/sbin/sshd", "-D", "-e"]
