# venv refuses paths containing ':' — use e.g. `make setup VENV=~/.venvs/project-facts`
VENV ?= .venv
PY := $(VENV)/bin/python

.PHONY: setup test lint format ingest eval

setup:
	python3 -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e ".[dev]"
	@test -f .env || cp .env.example .env

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check src tests

format:
	$(PY) -m ruff format src tests
	$(PY) -m ruff check --fix src tests

ingest:
	$(PY) -m sustaincheck ingest

eval:
	$(PY) -m sustaincheck eval
