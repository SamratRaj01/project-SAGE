# python -m venv refuses paths containing ':', so there the venv lives in ~/.venvs and .venv links to it
ifneq (,$(findstring :,$(CURDIR)))
VENV ?= $(HOME)/.venvs/sustaincheck
else
VENV ?= .venv
endif
PY := $(VENV)/bin/python

.PHONY: setup test lint format ingest eval serve dev web-test

setup:
	python3 -m venv "$(VENV)"
	@if [ "$(VENV)" != .venv ] && [ ! -e .venv ]; then ln -s "$(VENV)" .venv; fi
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

serve:
	$(PY) -m sustaincheck serve

dev:
	./scripts/dev.sh

web-test:
	npm --prefix frontend test
