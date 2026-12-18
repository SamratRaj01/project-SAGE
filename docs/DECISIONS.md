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

### D-017 · Report header on every chunk · 2026-12-04
**Context:** Queries that name the institution missed answers in chunks that don't: "what was
the electricity usage" found `12,886.625` at rank 1, "... of snhu" at rank 31. "SNHU" appears in
88 of 372 chunks (mostly narrative), while the form tables that hold the numbers never say it.
6 of the 7 eval misses named SNHU, and without the name all 6 landed in the top 3: D-013's
"vector search ranks number lookups poorly" was mostly this name effect. Report fields in
metadata alone can't fix it (Chroma ranks by vector distance only). Design and in-memory
comparison: `docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`.
**Decision:** Every chunk has a `ChunkHeader` (`schemas.py`): the report's `ReportInfo`
(institution, short name, title, date, from `config/reports.yaml`), a section path (empty for
now) and the PDF pages it covers. Ingest embeds the rendered header + the body, e.g.
`Southern New Hampshire University (SNHU) | STARS Report | February 2026`; the stored and
displayed text stays the body. The header carries both name forms and month + year only (a
number stamped on every chunk is noise for claim numbers). Chroma metadata gets `institution`,
`short_name`, `report_title`, `report_date` (int `YYYYMMDD`), `page_start`/`page_end` and `header`.
Ingest skips a report only when the stored ids, texts and metadata all match, so `reports.yaml`
edits and chunking changes re-embed without `--force`; a report with no `reports.yaml` entry
stops ingest before Docling runs. Eval questions get a `kind` (report / everyday / claim), and 21
everyday and claim questions were added; `eval` reports each kind.
**Evidence** (`sustaincheck eval`, top 5; everyday + claim pooled):

| | Report wording (16) hit@3 / MRR | Everyday + claim (21) hit@3 / MRR | Relevance gap | Self-retrieval top-1 / top-3 |
|---|---|---|---|---|
| Before (D-013 index) | 56% / 0.42 | 43% / 0.35 | 0.433 | 60% / 80% |
| Header | 94% / 0.77 | 81% / 0.79 | 0.506 | 45% / 75% |

**Consequences:** Kept: MRR up and hit@3 not down in both groups. One answer left the top 5:
"What are the university's emissions from purchased electricity?" (found at rank 2 before; the
query names no institution and its answer chunk now competes with chunks that gained from the
shared header). The remaining misses are wording mismatches ("online" vs "distance education",
"heating" vs "stationary combustion"). Self-retrieval drops because its 30-word probes carry no
header while every chunk does (chunk-to-chunk cosine mean 0.37 -> 0.55); it stays a sanity
check. The relevance gap widens, so a shared header doesn't blur scores. A new report needs a
`reports.yaml` entry. Supersedes the D-014 baseline numbers.

### D-018 · Cross-encoder reranking, MiniLM by default, with an off switch · 2026-12-04
**Context:** With the header (D-017), answers are mostly found but not at the top: report-wording
MRR 0.77, and 4 of 21 everyday and claim questions fell outside the top 5. A cross-encoder reads
the query and a chunk together, so it can rerank the vector top 20 on meaning rather than vector
distance. In-memory comparison on the header index (design spec
`docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`):

| Top 20 reranked by | Report wording (16) hit@3 / MRR | Everyday + claim (21) hit@3 / MRR | Per query, Apple GPU / CPU |
|---|---|---|---|
| none (vector + header, in-memory run) | 94% / 0.77 | 81% / 0.81 | ~0.1 s |
| ms-marco-MiniLM-L-6-v2 (23M) | 100% / 0.92 | 90% / 0.79 | 0.07 s / 0.16 s |
| bge-reranker-base (278M) | 94% / 0.85 | 76% / 0.76 | 0.49 s / 0.92 s |
| bge-reranker-v2-m3 (568M) | 100% / 0.96 | 95% / 0.91 | 1.95 s / 3.29 s |
| Qwen3-Reranker-0.6B | 81% / 0.61 | 86% / 0.79 | 5.0 s / not run |

BM25 candidates merged into the pool added nothing on top of v2-m3 (same numbers, slower).
**Decision:** The retriever fetches the vector top `reranking.candidates` (20), scores each
`header + body` with a cross-encoder (`reranking/cross_encoder.py`, sigmoid scores 0-1), and returns
the top k by that score. `SearchResult` keeps the cosine `score` and adds `rerank_score`; the
search page shows the reranker score when there is one. Default model: MiniLM (Samrat's call:
~20x cheaper than v2-m3, accepting its two known everyday misses); v2-m3 is one setting away
(`reranking.model_name`). `reranking.enabled: false` turns reranking off without code changes,
and `search` / `eval` take `--no-rerank` for one run. BM25 is deferred until a test shows the
vector top 20 missing answers.
**Evidence** (`sustaincheck eval`, top 5; `data/processed/eval-2-header.txt` vs `eval-3-rerank.txt`):

| | Report wording (16) hit@3 / MRR | Everyday + claim (21) hit@3 / MRR | Relevance gap | Self-retrieval top-1 / top-3 |
|---|---|---|---|---|
| Header, no reranker | 94% / 0.77 | 81% / 0.79 | 0.506 | 45% / 75% |
| Header + MiniLM | 100% / 0.92 | 90% / 0.79 | 0.506 | 90% / 95% |

**Consequences:** Kept: MRR up and hit@3 not down in both groups; no answer left the top 5. The
everyday + claim MRR gain is small (0.786 -> 0.794): two answers came into the top 3 from outside
the top 5 ("emissions from purchased electricity", "over 96% study online"), but two that were #1
slipped to #2 (one moved up to #1), so hit@1 for that group fell from 76% to 71% (16 -> 15 of 21).
The two remaining misses are the wording mismatches MiniLM can't bridge ("classes only online",
"heating buildings"); v2-m3 finds both. `eval --no-rerank` reproduces the D-017 numbers exactly.
The relevance gap reads the best cosine from the store, so the reranker doesn't change it; a later
"No source found" threshold must say whether it reads cosine or `rerank_score`. Costs: a ~90 MB
model loaded at startup and ~0.07 s (GPU) / ~0.16 s (CPU) per search. One report and 37 questions
written after reading it, so revisit the model choice on real drafts. Supersedes the D-017 baseline
numbers.

### D-019 · Modules depend on protocols; only the factory knows concrete classes · 2026-12-04
**Context:** The ground rules say `factory.py` is the single place to swap implementations, but
the retriever and Pipeline 1 were typed against `ChromaVectorStore`, `Embedder` and
`DocumentChunker`. Swapping the store (sqlite-vec is on the plan) or the embedder would have meant
editing every consumer, and the test fakes only worked by duck typing that a type checker flags.
**Decision:** `interfaces.py` holds `typing.Protocol`s for the four swappable parts: `Chunker`,
`Embedder`, `VectorStore`, `Reranker`. Consumers (retriever, pipelines, API, eval) depend on
those; only `factory.py` imports the concrete classes, and its `build_*` functions return the
protocol types. The concrete embedder is renamed `SentenceTransformerEmbedder` so `Embedder`
names the role. `Retriever.vector_search` gives cosine-only results (used by `search` and the
eval's relevance gap), so nothing reaches into the store to bypass the reranker. Eval checks
raise `RuntimeError` for bad data instead of `AssertionError`.
**Consequences:** A new implementation needs a class with the protocol's methods and one line in
`factory.py`. `tests/test_architecture.py` fails if any other module imports a concrete
component, and checks that each concrete class and test fake has its protocol's members (no type
checker is installed, so that test is the guard). Protocols are structural: a missing method is
caught by that test, a wrong signature only by a type checker.


### D-020 · Admin uploads: every document must be marked before it enters the library · 2026-12-10
**Context:** Reports are added from the command line, with their details typed into
`config/reports.yaml`; ingest stops if an entry is missing. A future admin upload site would
replace that file edit, and an unmarked or misdated report would mislabel every passage in it.
**Decision:** When an upload site is built, it must require each document's institution, title and
date (the `ReportInfo` fields) before ingest, the same rule as today. Details read from the cover
may pre-fill the form, but a person confirms them. Not built yet.
**Consequences:** No path into the library skips the marking. The details need a home the site can
write to (today: `reports.yaml`). The app has no login (D-016), so who may upload has to be
decided before the site is built.

### D-021 · A changed PDF invalidates its cached Docling JSON · 2026-12-10
**Context:** Docling output was reused whenever the JSON existed, so a corrected PDF saved under the
same name was silently ignored unless someone ran `ingest --force`.
**Decision:** `load_document` compares the PDF's SHA-256 with `origin.binary_hash`, which Docling
already stores in the JSON (low 64 bits), and parses again when they differ. The cache is still used
when the PDF is absent or the JSON records no hash. Amends D-005's caching rule.
**Consequences:** Updating a report means replacing the PDF and running `sustaincheck ingest`. The
whole report is still re-embedded when any chunk changes. Existing caches need no migration.

### D-022 · Claim extraction: the LLM lists claims, code checks them · 2026-12-10
**Context:** First half of Pipeline 2. Approved design:
`docs/superpowers/specs/2026-12-10-claim-check-design.md`. There is no API key yet.
**Decision:** `ClaimExtractor` asks an `LLMClient` (protocol) for claims with their exact words.
Code drops a claim whose quote isn't in the draft and lists numbers no claim covers as
`not_checked`; a number counts as covered only if the claim's own text states it. What the app
returns (`CheckResult`, with `schema_version`) is separate from what the LLM returns
(`ExtractedClaims`). Verdicts are the proposal's three; a plainly wrong claim is `needs_a_fix`.
Who "we" means is the `institution` setting. Until there is a key, `llm.provider: fake` uses keyword
rules, and the CLI says so on every run.
**Consequences:** A real provider is one class in `llm/` and one branch in `factory.build_llm`.
`eval-claims` on the fake model only shows that the code runs. Percentages are never scaled by 100
(the report's `0.2003864` is 0.2%).

### D-023 · Gemini Flash-Lite as the LLM · 2026-12-10
**Context:** Samrat has a Gemini key and asked for the simplest Flash model. D-022's keyword
stand-in is no longer needed.
**Decision:** `llm/gemini.py` calls `gemini-3.5-flash-lite` ($0.30 in / $2.50 out per 1M tokens;
free tier available) through the Interactions API, since Google now calls `generateContent` legacy.
The output schema is sent with the request and validated again in code, with one retry.
`store=False`, because the default keeps requests on Google's servers (1 day free, 55 days paid).
An unfinished answer is an error, never a short list of claims. Tests use a scripted client.
Supersedes the fake-model part of D-022; the rest of it stands.
**Consequences:** `llm.model` switches to `gemini-3.8-flash` without code changes. On the free tier
Google may use the content to improve its products, so only public or self-written text goes to it
until there is written permission and a paid tier. The proposal's model comparison is still to do.

### D-024 · Claim check: the LLM judges, code can overrule it · 2026-12-10
**Context:** Second half of Pipeline 2. On unseen claims Gemini read STARS's `0.4237` (percent, printed
with no sign) as 42% and approved "half of SNHU's electricity comes from solar panels", even though
the prompt warned about it.
**Decision:** `ClaimVerifier` sends the top passages and one claim, and gets a verdict with a passage
id, quote, number pairs and rewrite. Code checks the quote is in the passage, the numbers agree
(`verification/numbers.py`), and the rewrite has no number from outside the quote. One retry with the
reason, then `no_source_found`; a bad rewrite alone keeps `needs_a_fix` without one. Known traps are
handled in code, not only in the prompt: a % sign is added to percentage fields before the LLM sees
them, kWh is rejected against MWh, and the extractor writes "half" as 50% so it gets compared.
**Evidence** (`gemini-3.5-flash-lite`, self-written claims): first unseen set, 8/10 wrong claims caught
and 2/6 false alarms; second unseen set, after fixes, 7/8 and 2/8; all 42 drafts after tuning on both,
25/25 and 2/19. Verdict matched on 42/44.
**Consequences:** The last row is a regression baseline, not an accuracy estimate. Both remaining
false alarms are search misses (the passage isn't in the top 20). A claim without digits that the LLM
misses isn't reported anywhere. `no_source_found` after a failed check explains itself; otherwise it
carries nothing.

### D-025 · One request per draft check · 2026-12-10
**Context:** Stage 3 of the claim-check design: the API route and the screen. A check takes about 5 s
per claim.
**Decision:** `POST /api/check` takes `{text}` and answers with the whole `CheckResult` when done; the
screen shows a spinner that says how long to expect. Considered: streaming claims as they finish, or
a background job with polling. Both show progress but add state to the API and frontend; basics
first. The LLM client is built per check, so a missing key leaves search working. An empty library
is refused (503), because every claim would come back as "No source found". LLM failures are 502
with the reason, and the frontend now shows the reason of any 5xx that has one. Both screens stay
mounted, so switching doesn't lose a draft or a running check; no router.
**Consequences:** Leaving the page doesn't stop a check that has started, so it is still paid for. A long
draft can outlast a proxy timeout when hosted; streaming or parallel checks would fix that. The
screen tells users the draft goes to Google Gemini.

### D-026 · Repo-local venv, `make dev` without bash · 2026-12-14
**Context:** `make dev` failed on a collaborator's Windows machine. Windows paths always contain `:`
(`C:\...`), so D-011 sent every Windows checkout to the same `~/.venvs/sustaincheck`, and checkouts
collided. `scripts/dev.sh` needed bash and curl, and the Makefile assumed `.venv/bin/python`.
**Decision:** The venv is always `.venv` in the repo (`VENV=` still overrides). The Makefile uses
`.venv/Scripts/python.exe` and `python` on Windows, `.venv/bin/python` and `python3` elsewhere, and
copies `.env` with Python instead of `cp`. `scripts/dev.py` (standard library only) replaces
`dev.sh`: it waits for `/api/health`, starts Vite and stops both on Ctrl+C (`taskkill /T` on
Windows). `.gitattributes` normalises line endings to LF in the repo. Supersedes D-011.
**Consequences:** On macOS/Linux, a repo path containing `:` makes `python -m venv` fail again; move
the repo or pass `VENV=<path>`. Windows still needs GNU make (e.g. `winget install GnuWin32.Make`),
or run `.venv\Scripts\python scripts\dev.py` directly.

### D-027 · Fact entries: form fields indexed on their own · 2026-12-15
**Context:** Short searches missed. For "employees", MiniLM put commuting and benefits passages above
the headcount; the 96.15% online-student figure sits in a passage mostly about reporting methods
(vector rank 46 for "online students"). On 36 terse queries the answer was in the vector top 20 94% of
the time but in the final top 5 only 78%. bge-reranker-v2-m3 over 50 passages reached 92%, at about
3 s or more per search on an Apple GPU, which we can't afford. BM25 and a larger candidate pool added
little.
**Decision:** `ingestion/facts.py` copies every "label: value" form field with a number out of the
chunks (no LLM, nothing reworded) into a second Chroma collection, `<collection>_facts`. A fact is
embedded with the report header and points to its passage through its id. A fact the report repeats is
kept once, for the first passage, so its copies can't fill the results. Search embeds the query once,
gets the top 20 passages and top 10 facts, reranks them in one batch (facts without the header), and
ranks each passage by the higher of its own score and its best fact's. Results are still passages.
`facts.enabled: false` / `--no-facts` searches passages only; ingest always builds facts, so switching
back never finds stale ones. Facts need the reranker: with `--no-rerank` search is plain cosine.
Needs chromadb >= 1.5 (query by ids).
**Evidence** (`sustaincheck eval-compare`, MiniLM, hit@1 / hit@5):

| Questions | Vector only | + reranker (before) | + facts |
|---|---|---|---|
| report (16) | 62% / 100% | 88% / 100% | 94% / 100% |
| everyday (13) | 69% / 77% | 69% / 85% | 69% / 92% |
| claim (8) | 88% / 88% | 75% / 100% | 75% / 100% |
| short (68) | 34% / 76% | 49% / 85% | 81% / 99% |
| sloppy (20) | 30% / 65% | 25% / 65% | 35% / 75% |
| text (14) | 64% / 86% | 79% / 100% | 79% / 100% |
| Median time per search (Apple GPU) | 49 ms | 206 ms | 235 ms |

6- and 30-word snippets of passages: top-3 65% -> 64% and 95% -> 95%. `eval-claims`, one run: 25/25
wrong claims caught, 1/19 false alarms (D-024: 2/19), 43/44 verdicts matched.
**Consequences:** About half the `short` questions were used for tuning and the rest were written after
seeing the facts, so that row is optimistic; `sloppy` and `text` were never tuned on. Typos remain weak
("stars raiting"). Reranking 10 passages instead of 20 saves about a third of the rerank time and
keeps the gain on short searches, but loses 2-3 points on passage snippets. The rules fit STARS forms;
a report without "label: value" fields gets no facts and searches as before. Replaces the planned
facts table for search; no unit or period is stored.

### D-028 · Ask the reports: answers whose numbers are checked against quotes · 2026-12-17
**Context:** Staff want a figure from the reports without opening the STARS PDF. Only the
Sustainability team uses the tool, so no login (D-016). Spec:
`docs/superpowers/specs/2026-12-17-report-qa-design.md`.
**Decision:** `qa/answerer.py` follows the claim verifier (D-024): the question is searched as is
(top 5 passages), one Gemini call returns citations (passage id + exact quote), the answer and
`found`. Code checks that every quote is in the passage it names and that every number in the answer
agrees (`numbers_agree`, 1% tolerance) with a number in a cited quote; allowed besides: a year equal
to a cited report's year, a number the question itself contains. A kWh/GWh/... answer needs that
unit in a quote. A rejected answer gets the reason and one retry; after two it is withheld ("This
couldn't be answered from the reports with a quote that checks out."). `found: false` gives "The
reports don't say." The quote lookup, STARS percent signs and the energy-unit check moved to
`verification/evidence.py`, shared with the verifier (eval-claims unchanged: 44/44 found, 25/25
caught, 1/19 false alarms, 43/44 same verdict). `sustaincheck ask`, `POST /api/ask`, an "Ask the
reports" tab, and `sustaincheck eval-answers` with 10 questions STARS can't answer
(`config/eval_unanswerable.yaml`, each checked absent by search and in the report text).
**Evidence** (`eval-answers`, gemini-3.5-flash-lite; cited = the known value is in a cited quote):

| Questions | First prompt: answered / cited | Final: answered / cited |
|---|---|---|
| report (16) | 15 / 15 | 16 / 16 |
| everyday (13) | 11 / 10 | 12 / 10 |
| claim (8) | 8 / 8 | 8 / 8 |
| short (68) | 63 / 54 | 66 / 57 |
| sloppy (20) | 16 / 12 | 16 / 14 |
| text (14) | 13 / 13 | 14 / 14 |
| unanswerable (10), declined | 10 | 10 |
| withheld by the checks | 9 | 2 |

The first prompt lost 9 answers to the checks: the model cited the data block's tag instead of `p2`,
or rounded 57.79 to 60. The prompt now names the ids, allows rounding by at most 1% and keeps ids
out of the answer. After review, two holes in the number check were closed: a number from the
question is accepted only beside a number from a quote ("Is it 90%?" -> "Yes, 90%" is withheld), and
a bound ("under 100,000") must be within 10% of the quoted value. "Final" is the run after both.
**Consequences:** "Cited" undercounts: several misses are right answers to a different reading
("STARS rating" -> Silver, not the 53.98 score; "on-campus students" -> "more than 3,000") or use
a different copy of the value. Some known answers may be wrong in the eval file ("scope 1" expects
2,670.08; the report's "Annual scope 1 GHG emissions" is 2,788.21): check before tuning. One passage
set per question, no follow-ups; a question needing passages from far apart in the report can come
back "not found". Each question costs one or two Gemini calls.

### D-029 · Sources carry their passage · 2026-12-17
**Context:** a quote alone can hide its context (another year, a sub-total). The team wants to open
the passage behind a source on a claim card or an Ask answer.
**Decision:** `Evidence.passage` holds the body of the passage the quote was checked against, set
in `find_evidence`. The shared `EvidenceItem` caption is a button that opens it, quote highlighted.
**Alternatives:** fetch on click (`GET /api/chunks/{id}`): smaller responses, but chunk ids are
positions, so after a re-ingest an old id can point at another passage.
**Consequences:** ~1-2 KB more per source in API and `--json` output. No LLM change: the passage is
added after the model replies. Spec: `docs/superpowers/specs/2026-12-17-source-passages-design.md`.

### D-030 · Claim check: a wrong value is a fix, not "no source"; watts are not energy · 2026-12-17
**Context:** "total water usage is 20 and the electricity usage is 10 watt" flipped between
`no_source_found` and `needs_a_fix` from run to run, on its own or with the other claim. Search
found the right passages every time ("Total water withdrawal: 4,151,402,773", "Total electricity
consumption: 12,886.625"). Gemini's reasons showed the cause: "No passage measures total water usage
as 20", i.e. it read `no_source_found` as "no passage gives this number".
**Decision:** the verifier prompt (D-024) now says a passage measuring the same thing in other words
covers a claim even if the number or unit differs; `no_source_found` means no passage reports the
measure at all, whatever its value, or the claim names a year the passages don't cover; watts and
kilowatts are power, not energy. `other_energy_unit` also flags watt, kW, MW (not "megawatt-hour"),
so a `holds_up` in watts needs the unit in the quote. The sentence is a test draft.
**Alternatives:** lower the temperature (hides the misreading, and Gemini 3 is meant to run at its
default); send more passages (the right one was already in the top 5).
**Evidence:** the water claim alone, 7 probes before: 0 found, after: 5/5 `needs_a_fix`.
`eval-claims` (46 claims, 2 new) before: 46/46 found, 27/27 caught, 1/19 false alarms, same verdict
45/46; after (2 runs): 27/27 and 27/27 caught, 1/19 false alarms, same verdict 44/46 and 45/46.
**Consequences:** "SNHU earned a STARS Silver rating in 2020" is still `needs_a_fix` in some runs
(the report only covers 2026); "SNHU burned no coal" misses as before. Single runs vary by 1-2
verdicts, so judge prompt changes on more than one run. Rewrites can add a unit the report doesn't
print ("4,151,402,773 gallons"); units in rewrites are not checked.
