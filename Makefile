VENV := .venv
PY := $(VENV)/bin/python

.PHONY: setup test lint typecheck corpus proof

setup:
	python3.12 -m venv $(VENV)
	$(VENV)/bin/pip install -e ".[dev]"

test:
	$(PY) -m pytest

lint:
	$(VENV)/bin/ruff check .
	$(VENV)/bin/ruff format --check .

typecheck:
	$(VENV)/bin/mypy src

corpus:
	$(PY) -m eval_gated_rag.corpus build
	$(PY) -m eval_gated_rag.corpus verify

proof:
	$(PY) -m eval_gated_rag.campaign oracle-proof
