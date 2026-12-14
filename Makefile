# The venv always lives in the repo (D-026). Windows venvs put python in Scripts/, not bin/.
VENV ?= .venv
ifeq ($(OS),Windows_NT)
PYTHON ?= python
PY := $(VENV)/Scripts/python.exe
else
PYTHON ?= python3
PY := $(VENV)/bin/python
endif

.PHONY: setup test lint format ingest eval serve dev web-test

setup:
	"$(PYTHON)" -m venv "$(VENV)"
	"$(PY)" -m pip install --upgrade pip
	"$(PY)" -m pip install -e ".[dev]"
	"$(PY)" -c "import os, shutil; os.path.exists('.env') or shutil.copy('.env.example', '.env')"

test:
	"$(PY)" -m pytest

lint:
	"$(PY)" -m ruff check src tests scripts

format:
	"$(PY)" -m ruff format src tests scripts
	"$(PY)" -m ruff check --fix src tests scripts

ingest:
	"$(PY)" -m sustaincheck ingest

eval:
	"$(PY)" -m sustaincheck eval

serve:
	"$(PY)" -m sustaincheck serve

dev:
	"$(PY)" scripts/dev.py

web-test:
	npm --prefix frontend test
