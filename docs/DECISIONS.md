# Decisions

One entry per decision. Never delete an entry; if a decision changes, add a new one that
supersedes it. Format: context -> decision -> consequences.

---

### D-001 · Basics first, optimise later · 2026-12-01
**Context:** The technical proposal targets sqlite-vec, bge embeddings, a facts table, hybrid search
and a reranker. The working notebook MVP uses Chroma, Qwen3-Embedding and vector-only search.
**Decision:** Keep the notebook's pipeline as-is: Docling -> tiktoken chunks (500 tokens / 50
overlap) -> Qwen3-Embedding-0.6B -> Chroma (cosine). No optimisation until every stage works end to
end.
**Consequences:** Proposal components get added later, each behind `factory.py`. Eval baseline to
beat: top-1 80% / top-3 95%.

### D-002 · Python package with src layout and a CLI · 2026-12-01
**Context:** The notebook can't be served or worked on in parallel.
**Decision:** Use a `src/sustaincheck/` package with one sub-package per stage, a Typer CLI, and
`pip install -e`. Modules exchange only `schemas.py` types, and `factory.py` wires the concrete
classes.
**Consequences:** A web API later is a thin layer over `factory.build_retriever()` etc. Swapping
Chroma -> sqlite-vec is a new class plus a one-line factory change.

### D-003 · Config: YAML for shared, .env for local · 2026-12-01
**Decision:** `config/settings.yaml` (committed) holds pipeline settings. `.env` (git-ignored) holds
machine-specific values and secrets. pydantic-settings merges them with priority env > .env > YAML
> defaults, using the prefix `SUSTAINCHECK_<SECTION>__<KEY>`. `.env` is also exported to
`os.environ` so libraries see `HF_TOKEN` or API keys.
**Consequences:** All code reads config through `get_settings()`. Relative paths resolve from the
project root.

### D-004 · Data stays out of git · 2026-12-01
**Context:** Internal SNHU reports and drafts may be confidential.
**Decision:** `data/raw`, `data/processed` and `data/vector_db` are git-ignored and shared outside
git.
**Consequences:** Teammates must copy report PDFs (or the cached Docling JSON) in by hand.

### D-005 · Report identity and caching · 2026-12-01
**Decision:** The source id is the PDF file stem; chunk ids are `{source}_chunk_{i}`. Docling output
is cached as JSON in `data/processed/` and reused, even without the PDF. Re-ingest is skipped when
stored ids match fresh ids, and `replace_source` deletes old chunks before inserting.
**Consequences:** Changing the embedding model needs `ingest --force`. Renaming a PDF creates a new
source.

### D-006 · Tests never load the real model · 2026-12-01
**Decision:** Unit tests use a deterministic fake embedder and a temporary Chroma DB. Real-model
checks live in `sustaincheck eval`.
**Consequences:** `make test` runs in under a second. Retrieval quality is checked by eval, not by
pytest.

### D-007 · Minimal comments · 2026-12-01
**Decision:** Comment only what's non-obvious and essential. No module docstrings or section
dividers. CLI docstrings stay, since they're the `--help` text.

### D-008 · Name: SustainCheck · 2026-12-01
**Decision:** The project is SustainCheck; the package, CLI and pip name are `sustaincheck`, and the
env prefix is `SUSTAINCHECK_`. This replaces `fact_checker`. The repo folder is `project-SAGE`.

### D-009 · Virtualenv outside the repo on this machine · 2026-12-01
**Context:** The project path contains `:` (`Applied AI:ML`), which `python -m venv` refuses.
**Decision:** The Makefile takes `VENV=<path>`. The local venv is `~/.venvs/project-facts`.

### D-010 · Per-machine VENV via Makefile.local · 2026-12-02
**Decision:** The Makefile does `-include Makefile.local` before `VENV ?= .venv`. `Makefile.local`
is git-ignored and sets `VENV` for machines whose repo path breaks `python -m venv`.
**Consequences:** Plain `make test`/`make lint` work on every machine; the shared default stays
`.venv`. Supplements D-009.

### D-011 · One venv setup for every machine · 2026-12-02
**Context:** D-009/D-010 needed a hand-written `Makefile.local` and a VS Code interpreter override
on any machine whose repo path contains `:`. Teammates had a different setup from Samrat's.
**Decision:** `make setup` always gives a `.venv` in the repo. If the path contains `:`, the venv
is created at `~/.venvs/sustaincheck` and `.venv` is a symlink to it. `VENV=` can still override.
`Makefile.local` support and the VS Code interpreter setting are removed; `.gitignore` ignores
`.venv` as a folder or a link.
**Consequences:** Same commands on every machine (`source .venv/bin/activate`, `make test`), and VS
Code finds `.venv` without configuration. Supersedes D-009 and D-010.

### D-012 · Web API with FastAPI · 2026-12-02
**Context:** Each CLI call is a new process, so the embedding model reloads every time. M3 needs a
"Check a draft" screen, which needs a long-running backend.
**Decision:** `api/app.py` holds a FastAPI app served by uvicorn (`sustaincheck serve`). The
retriever is built once in the app's lifespan via `factory.build_retriever`; `create_app(retriever)`
accepts a ready one so tests use the fake embedder. Request and response shapes live in
`schemas.py`. Endpoints for now: `GET /health`, `POST /search`. Host and port are in
`config/settings.yaml` under `api`.
**Consequences:** FastAPI reuses the Pydantic models we already have and gives `/docs` for free.
`/check` gets added once claims and verdicts exist. Any UI (Gradio, HTML) calls this API rather
than the pipeline directly. Concurrent requests share one model; fine for a demo, revisit if load
grows.
