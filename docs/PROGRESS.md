# Progress

Newest first. Update at the end of each work session: what was done, what's next, blockers.

## Milestones

| Milestone | Due | Status |
|---|---|---|
| M1 Planning and setup | Nov 22 | Done: proposals sent, repo set up |
| M2 Development: library + claim detection + retrieval | Nov 29 | **In progress.** Retrieval done; claim detection not started; no test drafts yet |
| M3 Working prototype: verdicts + "Check a draft" screen | Dec 6 | **Started.** Frontend app + search page done; verdicts and Check screen not started |
| M4 Testing: 30+ labelled drafts, catch rate / false alarms | Dec 12 | Not started |
| M5 Handover | Dec 14 | Not started |

## Next up

- [ ] Claim extraction (`claims/`) behind an `llm/` provider interface
- [ ] First 10 test drafts with known errors (need samples from the Sustainability team)
- [ ] Pipeline 2 skeleton: draft -> claims -> evidence (`pipelines/check_draft.py`)
- [ ] `POST /api/check` once Pipeline 2 works, then the "Check a draft" screen in
  `frontend/src/features/check/` (M3)
- [ ] Dockerfiles + compose for the two-container hosting shape (D-015), when hosting is needed
- [ ] Server sizing: test bge-reranker-v2-m3 against MiniLM on real drafts (D-018: v2-m3 finds
  the two everyday misses but costs ~3.3 s per query on CPU)
- [ ] Stage 2 of the chunk header: STARS section path (impact area > credit > indicator),
  measured on its own (design spec, `docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`)
- [ ] After claim checking works: match chunks by content so an update re-embeds only what changed,
  and keep replaced chunks as old versions, hidden from search (needs a design first)
- [ ] Later: admin upload site. Every document must be marked (institution, title, date) and
  confirmed by a person before ingest; needs an access decision first (D-020)

## Blockers / waiting on

- Sustainability team: approved source list + precedence rule, internal reports, sample past drafts,
  written permission for the LLM API
- Confirm which STARS report is current: the proposals cite Jan 2025, but `data/` has Feb 2026
- LLM API credits / key

## Log

### 2026-12-10
- Fixed: replacing a report PDF under the same file name was ignored (the old cached JSON was
  reused and ingest said "already embedded"). Ingest now re-parses when the PDF's hash differs from
  the one in the cache (D-021). 4 new tests in `tests/test_parser.py`; 81 Python tests pass.
- Measured on STARS (60 simulated edits each): a small edit changes 1 chunk; a new paragraph changes
  ~2 (max 10) but shifts the position-based ids of ~28 (max: all of them).
- Recorded the marking rule for a future admin upload site (D-020).

### 2026-12-04
- Named-institution queries missed: "what was the electricity usage of snhu" ranked the answer
  31st, without "of snhu" 1st. The answer tables never say SNHU; 88 narrative chunks do.
- Chunk header (D-017): every chunk carries its report's institution, title, date and PDF pages
  (`config/reports.yaml`, `ChunkHeader` in `schemas.py`), embedded above the body; Chroma metadata
  gets the report fields and pages. Ingest re-embeds when the header or chunking changes, without
  `--force`, and stops before parsing if a report has no `reports.yaml` entry.
- Cross-encoder reranking (D-018): the vector top 20 reranked by MiniLM on header + body.
  `reranking.enabled` switches it off; `search` / `eval` take `--no-rerank`. The search page
  shows the reranker score when there is one.
- Eval questions now have a `kind`; 21 everyday and claim questions added (37 in all).
- Eval runs (`data/processed/eval-*.txt`, top 5; everyday + claim pooled):

  | Run | Report wording (16) hit@3 / MRR | Everyday + claim (21) hit@3 / MRR |
  |---|---|---|
  | 1 Before | 56% / 0.42 | 43% / 0.35 |
  | 2 Header | 94% / 0.77 | 81% / 0.79 |
  | 3 Header + MiniLM | 100% / 0.92 | 90% / 0.79 |

- Tested and not taken (design spec): BM25 and hybrid (no gain on top of a reranker),
  bge-reranker-base and Qwen3-Reranker (worse than MiniLM). bge-reranker-v2-m3 is best (95% / 0.91
  on everyday + claim) but ~20x slower; MiniLM is the default for now (Samrat).
- Review fixes: `sentence-transformers>=4.0`; the relevance gap reads the best cosine (0.506
  with or without the reranker); `reports.yaml` rejects misspelled keys. Then the review's minors:
  `ingest` checks `reports.yaml` before loading any model and prints a one-line error; the
  retriever takes any `Reranker` (protocol); header month names no longer follow the locale;
  reranker scores under 0.005 show as "<0.01"; `reports.yaml` is on the diagram.
- Design pass (D-019): `interfaces.py` protocols (Chunker, Embedder, VectorStore, Reranker); only
  `factory.py` imports concrete classes, enforced by `tests/test_architecture.py`;
  `Retriever.vector_search` for cosine-only results.
- 77 Python tests, 31 frontend tests pass. Design and plan:
  `docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`,
  `docs/superpowers/plans/2026-12-04-chunk-header-rerank.md`.

### 2026-12-03
- Frontend (D-015): separate `frontend/` app (Vite + React + TypeScript). API layer
  (`src/api/`, only place that calls `fetch`), hooks (`useSearch`, `useLibraryInfo`), container +
  presentational components in `features/search/`. Search page: query, report filter, result
  count, results with report name, passage (collapsible) and score; loading, empty, error states.
  28 Vitest tests (mocked fetch), oxlint clean, build ok.
- Backend routes moved under `/api` (`/api/health`, `/api/search`); 28 Python tests pass.
- `make dev` (`scripts/dev.sh`) starts the API, waits for the model, then Vite (proxying `/api`);
  Ctrl+C stops both. Checked live against SNHU_STARS_2026 (372 passages).
- No authentication (D-016), superseding the plan's "login required".
- Hosting shape decided, not built: two containers behind one domain (Caddy serves the built
  frontend and proxies `/api` to FastAPI).
- Design and plan: `docs/superpowers/specs/2026-12-03-frontend-design.md`,
  `docs/superpowers/plans/2026-12-03-frontend-search.md`.

### 2026-12-02
- One venv setup for everyone (D-011): `make setup` creates `.venv`, or, if the repo path
  contains `:`, a venv in `~/.venvs/sustaincheck` with `.venv` linked to it. Dropped
  `Makefile.local` and the VS Code interpreter override.
- The repo folder is now `Applied AI-ML` (no `:`), so this machine uses a plain `.venv` in the
  repo. Rebuilt it; lint clean, 19 tests pass, eval unchanged (168 chunks, top-1 80% / top-3 95%,
  gap 0.383).
- FastAPI skeleton (D-012): `sustaincheck serve` / `make serve`, `GET /health`, `POST /search`.
  The model loads once at startup; searches against the real library take ~40-130 ms. 25 tests
  pass (6 new API tests on the fake embedder).
- Pipeline diagram `docs/pipeline.svg` (generated by `docs/pipeline_svg.py`): both pipelines plus
  the API, planned stages dashed, LLM calls tinted. Shown in the README and PROJECT_PLAN.
- Chunking switched to Docling's HybridChunker (D-013): Qwen3 tokens, 256 max, heading-prefixed,
  small chunks packed, `always_emit_headings` on (the default dropped 68 items incl. the cover
  line). On 16 known-answer questions: hit@3 38% -> 50%, MRR 0.31 -> 0.41. Re-ingested: 372
  chunks, gap 0.43, self-retrieval 60% / 80%. `tiktoken` removed. 23 tests pass.
- Finding: vector search misses most number lookups (energy, water, emissions) even when the chunk
  holds the value. The facts table / keyword search in the plan is what fixes this.
- `sustaincheck eval` now runs 16 known-answer questions from `config/eval_questions.yaml`
  (D-014): hit@1 31%, hit@3 56%, hit@5 56%, MRR 0.42. 7 misses, all number lookups. 27 tests pass.

### 2026-12-01
- Turned the MVP notebook into the `sustaincheck` package: parse -> chunk -> embed -> store ->
  retrieve, plus the `sustaincheck` CLI (`ingest`, `search`, `eval`, `config`).
- Config: `config/settings.yaml` (shared) + `.env` (local), loaded via pydantic-settings.
- 19 unit tests (fake embedder, no model download); ruff lint.
- Ingested SNHU_STARS_2026: 168 chunks. Eval: self-retrieval top-1 80% / top-3 95%, relevance gap
  0.38. Matches the notebook.
- Added CLAUDE.md, docs/PROJECT_PLAN.md, this file and DECISIONS.md. These came after the first
  commit ("initial setup") and aren't committed yet.
