# SustainCheck

SNHU capstone (Prazol Basnet, Samrat Sharma) for the SNHU Sustainability Team. Checks sustainability
claims in drafts against approved, dated SNHU reports.

- `docs/PROJECT_PLAN.md`: plan, target architecture, milestones (digest of the proposal PDFs)
- `docs/PROGRESS.md`: milestone status, next up, blockers, dated log. **Update it at the end of
  each work session.**
- `docs/DECISIONS.md`: numbered decision log. **Add an entry for every non-trivial design choice;
  never edit or delete old ones, supersede them.** Check it before changing something that was
  decided.

## Ground rules

- **Basics first. Do not optimise the pipeline** (facts table, hybrid search, reranker, sqlite-vec,
  chunking strategy) unless explicitly asked. Get each stage working end to end, then optimise.
- **Keep comments tight.** Only comment what's non-obvious and essential. No module docstrings,
  section dividers or comments restating the code. CLI command docstrings stay (they're `--help`).
- **Modular, so teamwork has no friction.** One concern per package; modules talk only through
  `schemas.py` types. Concrete classes get wired in `factory.py`, the single place to swap
  implementations.
- **Config only through `sustaincheck.config.get_settings()`.** Shared settings go in
  `config/settings.yaml`; machine-specific values and secrets go in `.env` (git-ignored). Env
  override: `SUSTAINCHECK_<SECTION>__<KEY>`. A new setting needs a field in `config.py` plus a YAML
  entry.
- **Never commit data** (`data/raw`, `data/processed`, `data/vector_db`). Internal reports may be
  confidential.
- **Notebooks are exploration only.** Working code lives in `src/`.

## Commands

```bash
make test      # unit tests: fake embedder, no model download, < 1s
make lint      # ruff (line length 100)
make format
sustaincheck ingest [PDF...] [--force]   # parse -> chunk -> embed -> store
sustaincheck search "query" [-k N] [--source NAME] [--full]
sustaincheck eval                        # sanity / self-retrieval / relevance-gap checks
sustaincheck config                      # resolved settings
sustaincheck serve [--host H] [--port P] # FastAPI on api.host:api.port; /docs for the UI
```

Run `make lint test` before calling a change done. After pipeline changes, also run
`sustaincheck eval`. Baseline on SNHU_STARS_2026: 168 chunks, self-retrieval top-1 80% / top-3 95%,
relevance gap ~0.38.

No deprecated APIs, including ones only the type checker flags (e.g. `@asynccontextmanager` with
`-> AsyncIterator[...]`; use `AsyncGenerator[..., None]`). These never warn at runtime, so also
check Pylance diagnostics on changed files.

## Architecture (current MVP: retrieval only)

```
src/sustaincheck/
  config.py                 pydantic-settings: init > env > .env > settings.yaml > defaults
  schemas.py                Chunk, SearchResult, IngestResult
  factory.py                build_embedder / build_store / build_retriever
  cli.py                    typer app; heavy imports stay inside commands
  ingestion/parser.py       PDF -> DoclingDocument (cached JSON in data/processed) -> markdown
  ingestion/chunker.py      tiktoken windows, 500 tokens / 50 overlap
  embeddings/embedder.py    Qwen3-Embedding-0.6B via sentence-transformers
  store/chroma_store.py     Chroma persistent client, cosine; replace_source() per report
  retrieval/retriever.py    embed query -> top-k
  pipelines/build_library.py  Pipeline 1 (reports -> library)
  evaluation/retrieval_checks.py
  api/app.py                create_app(retriever=None): builds the retriever once in lifespan
```

Gotchas:
- Qwen3 is asymmetric. Use `embed_query` for searches (adds the "query" prompt) and
  `embed_documents` for chunks. Mixing them up silently degrades retrieval.
- The source id is the PDF stem (`SNHU_STARS_2026`). Chunk ids are `{source}_chunk_{i}`.
- `ingest` skips a report when its stored ids match the fresh chunk ids. Use `--force` after
  changing the embedding model.
- Docling conversion takes minutes. The cached JSON in `data/processed/` is reused when present,
  even without the PDF.
- A project path containing `:` breaks `python -m venv`. `make setup` handles it: the venv goes in
  `~/.venvs/sustaincheck` and `.venv` links to it. Either way, use `.venv`.

## Planned next (don't build ahead of the user asking)

New packages, each behind `factory.py`: `claims/` (claim extraction), `llm/` (provider interface;
strict JSON out), `verification/` (verdicts: Holds up / Needs a fix / No source found),
`pipelines/check_draft.py` (Pipeline 2), then `/check` in `api/`. Per the technical proposal, code
(not the LLM) compares numbers and verifies that quotes exist in the source.
