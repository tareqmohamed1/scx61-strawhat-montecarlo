# SCx61 Capstone — Monte Carlo pi with MPI
#
#   make up      start the 3-node cluster
#   make run     serial baseline + distributed MPI run (inside node0)
#   make bench   benchmark: 1, 2, 4, 6 workers x 3 runs (median)
#   make test    correctness check: serial vs MPI, prints PASS / FAIL
#   make down    stop the cluster
#
# Everything runs inside the cluster (node0) so the MPI ranks are
# really spread over node0/node1/node2 via the hostfile. If Docker
# is not available, the same scripts also run on a plain machine:
#   python3 src/serial/pi_serial.py
#   mpiexec -n 4 python3 src/distributed/pi_mpi.py
#   python3 tests/test_correctness.py
#   bash benchmarks/run_benchmarks.sh

.PHONY: up run bench test down help

help:
	@echo "Targets:"
	@echo "  make up      docker compose up -d --build (start the 3-node cluster)"
	@echo "  make run     serial + MPI pi runs inside node0"
	@echo "  make bench   benchmarks/run_benchmarks.sh inside node0"
	@echo "  make test    tests/test_correctness.py inside node0"
	@echo "  make down    docker compose down (stop the cluster)"

up:
	docker compose up -d --build

run:
	docker compose exec -u student -w /home/student/work node0 bash -c "python3 src/serial/pi_serial.py --points 1000000 && mpirun --hostfile hostfile -n 6 python3 src/distributed/pi_mpi.py --points 10000000 && mpirun --hostfile hostfile -n 6 python3 src/distributed/pi_integral.py --points 10000000"

bench:
	docker compose exec -u student -w /home/student/work node0 bash benchmarks/run_benchmarks.sh

test:
	docker compose exec -u student -w /home/student/work node0 python3 tests/test_correctness.py

down:
	docker compose down
