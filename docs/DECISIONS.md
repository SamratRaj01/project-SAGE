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

### D-013 · Chunk with Docling's HybridChunker · 2026-12-02
**Context:** D-001 kept the notebook's chunker: fixed 500-token windows (50 overlap) counted with
tiktoken `cl100k_base`, cut from Docling's markdown. Nobody chose tiktoken; it was inherited. It
counts in the wrong units for Qwen3 and cuts across sentences, tables and headings. Docling's
`HybridChunker` chunks the parsed document by structure and counts with the embedder's tokenizer.
**Evidence:** 16 questions with a known answer value in SNHU_STARS_2026 (hit = value appears in a
retrieved chunk), on a scratch collection:

| Chunking | Chunks | hit@3 | hit@5 | MRR | self top-1/top-3 | gap |
|---|---|---|---|---|---|---|
| tiktoken 500/50 (old) | 168 | 38% | 44% | 0.31 | 80% / 95% | 0.38 |
| HybridChunker 256, unpacked | 1177 | 31% | 44% | 0.34 | 90% / 100% | 0.35 |
| **HybridChunker 256, packed** | 372 | **50%** | **56%** | **0.41** | 60% / 80% | **0.43** |

Findings: (1) STARS has 1,108 headings, all level 1, so heading context is only the nearest field
label and the unpacked chunker gives tiny chunks (median 37 tokens). (2) By default HybridChunker
drops a heading that is directly followed by another heading: 68 text items lost, including the
cover line with the date, rating and score. (3) Every variant misses the energy, water and
emissions values even though the chunks contain them: vector search ranks number lookups poorly.
**Decision:** `ingestion/chunker.py` wraps `HybridChunker` with the embedding model's tokenizer,
`max_tokens: 256`, `merge_peers`, and `always_emit_headings=True` (no content lost). Each chunk is
embedded with its heading prepended (`contextualize`). Consecutive small chunks are then packed up
to 256 tokens (`chunking.pack`). The markdown export step and `tiktoken` are gone. Supersedes the
chunking part of D-001.
**Consequences:** Better answers on real questions (hit@3 +12 points, MRR +0.10, gap +0.05), but
the sample is small (2 of 16 questions). Self-retrieval drops to 60% / 80%: STARS repeats template
text across sibling credits, so a 30-word probe from a smaller chunk matches a near-identical
sibling. It is a sanity check, not the quality measure. Number lookups still need the planned facts
table and keyword search. Unit tests use a fake word tokenizer, but importing Docling's chunker
loads `transformers`, so `make test` takes ~2s instead of <1s. Changing chunk settings needs
`ingest --force`.

### D-014 · Known-answer questions in eval · 2026-12-02
**Context:** Self-retrieval and the single relevance-gap query can't compare chunking or search
changes: self-retrieval gets easier as chunks shrink and harder when a report repeats template
text (D-013). The D-013 comparison used a throwaway script.
**Decision:** `config/eval_questions.yaml` holds questions per source id, each with the answer value
exactly as the report prints it. `sustaincheck eval` reports hit@1/3/5 and MRR (a hit = the value
appears verbatim in a retrieved chunk) and lists misses. Path: `paths.eval_questions`. The file
lives in `config/` and is committed: the values come from the public STARS report.
**Consequences:** Retrieval changes get judged on this metric. Baseline (HybridChunker, D-013):
hit@3 56%, MRR 0.42 on 16 questions. It's verbatim matching, so it measures retrieval only, not
whether an answer is right. Internal reports should get their own questions only if they may be
committed; otherwise keep them out of git. 16 questions is small: add more with each report.

### D-015 · Separate React frontend, API under `/api` · 2026-12-03
**Context:** Clients (the Sustainability team) will need a web UI: search now, "Check a draft" for
M3. Options: plain HTML served by FastAPI, a separate frontend app, or Gradio/Streamlit.
Design: `docs/superpowers/specs/2026-12-03-frontend-design.md`.
**Decision:** `frontend/` is its own Vite + React + TypeScript app that talks to the backend only
over HTTP. Inside it: an API layer (`src/api/`, the only code that calls `fetch`; types mirror
`schemas.py`), custom hooks for data and state, and container + presentational components grouped
by feature (`features/search/`, later `features/check/`). No Redux or data-fetching library:
`useState` in hooks until two screens share state. Backend routes move under `/api`
(`/api/health`, `/api/search`). FastAPI stays API-only: no static files, no CORS. `make dev`
(`scripts/dev.sh`) starts both; Vite proxies `/api` to uvicorn. Hosting shape (not built yet): two
containers behind one domain, Caddy serving `frontend/dist` and proxying `/api` to FastAPI.
**Consequences:** Frontend and backend deploy independently; same origin, so no CORS. Adds a Node
toolchain (`npm`, Vitest, oxlint). The old `/search` and `/health` paths are gone. `/check` and
the Check screen slot into the same structure.

### D-016 · No authentication · 2026-12-03
**Context:** The plan's security section says "login required" (later milestones).
**Decision:** No authentication, per Samrat. Supersedes that line of the plan.
**Consequences:** Anyone who can reach the URL can search the library. Fine while it holds the
public STARS report. Revisit before internal (possibly confidential) reports are ingested or the
LLM-backed `/check` is exposed (spend).
