# SustainCheck

Checks sustainability claims in SNHU drafts against approved SNHU reports.
Plan: `docs/PROJECT_PLAN.md` · Status: `docs/PROGRESS.md` · Why things are the way they are: `docs/DECISIONS.md`.
Conventions for contributors and Claude Code: `CLAUDE.md`.

**Current status: working prototype.** Reports are parsed, chunked, embedded and searchable. Paste a
draft into the React frontend (`frontend/`) and each claim gets a verdict, its source and, if it
needs a fix, suggested wording. Checking needs a Gemini key in `.env`; searching doesn't. No hybrid
search yet.

![SustainCheck pipeline overview](docs/pipeline.svg)

*The whole flow: build the library, check a draft, serve it. Dashed stages are planned; tinted ones
call the LLM. Regenerate with `python docs/pipeline_svg.py`.*

## Setup

Requires Python 3.11+ and, for the frontend, Node.js 20+.

```bash
make setup                 # creates .venv in the repo, installs the package + dev tools, copies .env.example -> .env
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

The venv is always `.venv` in the repo, so checkouts never share one. On Windows, `make` needs GNU
make (`winget install GnuWin32.Make`). On macOS/Linux, `python -m venv` refuses a repo path
containing `:`; move the repo or pass `VENV=<path>` to `make`.

Without `make`:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

The first `ingest` or `search` downloads the embedding model (~1.2 GB) from Hugging Face.

## Usage

Put report PDFs in `data/raw/`. A cached Docling JSON with the same name in `data/processed/`
is reused, so parsing only runs again when the PDF changes.

```bash
sustaincheck ingest                          # build the library from every report in data/raw
sustaincheck ingest data/raw/X.pdf --force   # re-parse and re-embed one report
sustaincheck search "What STARS rating did SNHU receive?" -k 5
sustaincheck eval                            # retrieval checks, incl. known-answer questions
sustaincheck check draft.txt                 # check a draft's claims (needs a Gemini key in .env)
sustaincheck eval-compare                    # search with and without reranker and facts
sustaincheck eval-claims                     # score the check on config/test_drafts.yaml
sustaincheck config                          # print the resolved settings
sustaincheck serve                           # web API on http://127.0.0.1:8000 (or `make serve`)
```

`serve` loads the model once and keeps it in memory, so each search takes milliseconds. Every
CLI `search` reloads it. Try the endpoints at http://127.0.0.1:8000/docs:

```bash
curl -X POST localhost:8000/api/search -H 'content-type: application/json' \
     -d '{"query": "What STARS rating did SNHU receive?", "k": 3}'
```

`python -m sustaincheck ...` works the same as `sustaincheck ...`.

## Frontend

```bash
make dev        # API on :8000 + frontend on http://localhost:5173 ; Ctrl+C stops both
make web-test   # frontend unit tests (Vitest, no backend needed)
```

`make dev` runs `scripts/dev.py` (works on Windows too, or run `.venv\Scripts\python scripts\dev.py`
directly): it installs npm packages on first run, starts the API, waits for
the model to load, then starts Vite, which proxies `/api` to the API. Set `API_PORT` to use
another port. `npm --prefix frontend run build` writes static files to `frontend/dist`; in
production a web server serves them and proxies `/api` to FastAPI (D-015).

Inside `frontend/src`: `api/` is the only code that calls the backend (types mirror
`schemas.py`), `features/<screen>/` holds a page's container, hooks and components, and
`components/` holds shared pieces.

## Configuration

| File | In git? | What goes there |
|---|---|---|
| `config/settings.yaml` | yes | Shared pipeline settings: paths, chunk size, model, collection |
| `.env` | **no** | Your machine: device, log level, and later API keys |
| `.env.example` | yes | Template for `.env` |

Precedence: environment variables > `.env` > `settings.yaml` > code defaults.
Any YAML key can be overridden as `SUSTAINCHECK_<SECTION>__<KEY>`, e.g. `SUSTAINCHECK_EMBEDDING__DEVICE=cpu`.
Code reads settings only through `sustaincheck.config.get_settings()`.

## Project layout

```
config/settings.yaml          shared settings
config/eval_questions.yaml    known-answer questions per report, used by `eval`
data/
  raw/                        source PDFs            (git-ignored)
  processed/                  cached Docling JSON    (git-ignored)
  vector_db/                  ChromaDB files         (git-ignored)
docs/                         proposals, plan, progress log, decision log, pipeline diagram
frontend/                     React + TypeScript web UI (Vite)
scripts/dev.py                starts API + frontend (`make dev`)
notebooks/                    exploration; the original MVP notebook
src/sustaincheck/
  config.py                   settings (YAML + .env + env vars)
  schemas.py                  shared data shapes: Chunk, SearchResult, IngestResult
  factory.py                  builds components from settings (the one place to swap implementations)
  cli.py                      `sustaincheck` command
  ingestion/parser.py         PDF -> Docling doc (cached)
  ingestion/chunker.py        Docling doc -> structure-aware chunks (HybridChunker)
  embeddings/embedder.py      text -> vectors (handles Qwen3 query prompt)
  store/chroma_store.py       persist + search vectors
  ingestion/facts.py          form fields as their own search entries
  retrieval/retriever.py      query -> top-k chunks
  claims/, llm/, verification/  draft -> claims, the LLM client, claim + passages -> verdict
  pipelines/build_library.py  Pipeline 1: reports -> library
  pipelines/check_draft.py    Pipeline 2: draft -> verdicts
  evaluation/retrieval_checks.py  sanity, self-retrieval, relevance-gap and known-answer checks
  api/app.py                  FastAPI app: /api/health, /api/search, /api/check
tests/                        fast unit tests (fake embedder, no model download)
```

## Working on it as a team

- **One module per concern.** Each stage only talks to the next one through `schemas.py` types,
  so people can work on different folders without conflicts.
- **Swap implementations in `factory.py`.** For example, sqlite-vec replaces Chroma by adding
  `store/sqlite_store.py` with the same methods and changing `build_store`.
- **New stages get their own package**, and a new screen gets its own folder in `frontend/src/features/`.
- **Before pushing:** `make lint test`, plus `make web-test` and `npm --prefix frontend run lint`
  if you touched `frontend/`.
- **Data stays out of git.** Internal reports may be confidential. Share them through the team
  drive and drop them into `data/raw/`.
- **Notebooks are for exploration.** Move working code into `src/` and import it from there.
