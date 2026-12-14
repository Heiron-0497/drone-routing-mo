PYTHON ?= python
INSTANCE ?= instances/n15.json

run:
	$(PYTHON) main.py --instance $(INSTANCE)

test:
	$(PYTHON) -m pytest -v

instances:
	$(PYTHON) instances/generate.py

bench:
	$(PYTHON) experiments/run_benchmark.py
