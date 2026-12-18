# Progress

Newest first. Update at the end of each work session: what was done, what's next, blockers.

## Milestones

| Milestone | Due | Status |
|---|---|---|
| M1 Planning and setup | Nov 22 | Done: proposals sent, repo set up |
| M2 Development: library + claim detection + retrieval | Nov 29 | Done late: library, retrieval, claim extraction (D-022, D-023), test drafts |
| M3 Working prototype: verdicts + "Check a draft" screen | Dec 6 | Done late: verdicts and suggested wording (D-024), `/api/check` and the "Check a draft" screen (D-025) |
| M4 Testing: 30+ labelled drafts, catch rate / false alarms | Dec 12 | **Started.** 42 self-written drafts, catch rate and false alarms measured; no real past drafts yet |
| M5 Handover | Dec 14 | Not started |

## Next up

- [ ] Real past drafts from the Sustainability team to add to `config/test_drafts.yaml`
- [ ] The quoted claim can leave out a word like "More than", so pasting the suggested wording over
  it can read wrong ("More than less than 1%"). Fix in the extraction prompt, then `eval-claims`
- [ ] Search misses behind the 2 false alarms: "natural gas" and "coal" values sit in a crowded
  passage that isn't in the top 20
- [ ] Speed: claims are checked one at a time, ~5 s each
- [ ] Dockerfiles + compose for the two-container hosting shape (D-015), when hosting is needed
- [ ] Server sizing: test bge-reranker-v2-m3 against MiniLM on real drafts (D-018: v2-m3 finds
  the two everyday misses but costs ~3.3 s per query on CPU)
- [ ] Stage 2 of the chunk header: STARS section path (impact area > credit > indicator),
  measured on its own (design spec, `docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`)
- [ ] After claim checking works: match chunks by content so an update re-embeds only what changed,
  and keep replaced chunks as old versions, hidden from search (needs a design first)
- [ ] Later: admin upload site. Every document must be marked (institution, title, date) and
  confirmed by a person before ingest; needs an access decision first (D-020)

- [ ] Look at the Ask tab in a browser; check eval answers that look wrong ("scope 1" expects 2,670.08)
- [ ] Typos in searches: 75% in the top 5 against 99% for clean short ones (D-027)
- [ ] Re-ingest on every machine after merging `feature/fact-entries` (passages aren't re-embedded)

## Blockers / waiting on

- Sustainability team: approved source list + precedence rule, internal reports, sample past drafts,
  written permission for the LLM API
- Confirm which STARS report is current: the proposals cite Jan 2025, but `data/` has Feb 2026
- Written permission before unpublished drafts or internal reports go to Gemini (the key is paid, per
  Samrat, so Google doesn't use the content to improve its products)

## Log

### 2026-12-17
- Ask the reports (D-028, branch `feature/report-qa`): `sustaincheck ask`, `POST /api/ask` and a
  third tab. Answers cite the report's exact words; code checks every quote and number, one retry,
  otherwise the answer is withheld. `eval-answers`: 119/139 known answers cited, 10/10 unanswerable
  questions declined, 2 withheld. `eval-claims` unchanged after sharing the verifier's helpers.
- The browser view of the new tab was not looked at (no browser connected); the API was checked end
  to end through the Vite proxy.
- Claim check (D-030): a claim with the wrong number now comes back "needs a fix" instead of "no
  source found"; watts and kW are flagged as not energy. eval-claims: 46/46, 27/27 caught, 1/19.
- Sources open to their passage (D-029): click a source on a claim card or an answer to read the
  whole passage, quote highlighted. The passage travels with the source; no extra calls.

### 2026-12-15
- Short searches missed ("employees", "96% online"). Form fields are now indexed on their own and lift
  their passage (D-027, branch `feature/fact-entries`): 334 facts from STARS. Short searches in the top
  5: 85% -> 99%; about 30 ms more per search. Same MiniLM reranker.
- Eval: 102 new questions (short, sloppy, text; 139 in all) and `sustaincheck eval-compare`, which
  sets vector only, reranker and facts side by side with snippets and timing.
- `eval-claims`, one run: 25/25 wrong claims caught, 1/19 false alarms.

### 2026-12-14
- `make dev` failed on Windows, and Windows checkouts all shared `~/.venvs/sustaincheck` (every
  Windows path has `:`). The venv is now always `.venv` in the repo; the Makefile handles
  `Scripts/python.exe`; `scripts/dev.py` replaces `dev.sh`; `.gitattributes` keeps LF (D-026).
  Checked `make dev` + Ctrl+C on macOS; not yet run on Windows.

### 2026-12-10
- Fixed: replacing a report PDF under the same file name was ignored (the old cached JSON was
  reused and ingest said "already embedded"). Ingest now re-parses when the PDF's hash differs from
  the one in the cache (D-021). 4 new tests in `tests/test_parser.py`; 81 Python tests pass.
- Measured on STARS (60 simulated edits each): a small edit changes 1 chunk; a new paragraph changes
  ~2 (max 10) but shifts the position-based ids of ~28 (max: all of them).
- Recorded the marking rule for a future admin upload site (D-020).
- Claim extraction (D-022, branch `feature/extraction`): `sustaincheck check` and `eval-claims`,
  `LLMClient` protocol, `CheckResult` JSON, 10 test drafts.
- Gemini (D-023): `gemini-3.5-flash-lite` replaced the keyword stand-in. On our 10 drafts
  (3 runs): 12/12 claims found, 1 wrongly included (a rating and its score split in two), 3 given
  another type. Small, self-written drafts, so not a real accuracy figure. 133 Python tests pass.
- Claim check (D-024): `sustaincheck check` gives each claim a verdict, quote, source and corrected
  wording. First run on unseen claims: 16 claims, 8 of 10 wrong ones caught, 2 of 6 false alarms; after
  fixes, 16 new ones: 7 of 8 and 2 of 8. All 42 drafts now, after tuning on them: 25/25 caught,
  2/19 false alarms. Quote the unseen figures as the honest estimate. 176 Python tests pass.
- Found: the report's renewable energy share `0.2003864` is 0.2% (54.61 of 27,252.345 MWh), not 20%.
  The eval question "About 20% of SNHU's energy..." is a wrong claim; kept as a retrieval test.
- `POST /api/check` and the "Check a draft" screen (D-025), now the opening screen. Run in a browser
  with real Gemini on a 4-claim draft: all four verdicts right, in under 30 s. 184 Python and 50
  frontend tests pass.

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
