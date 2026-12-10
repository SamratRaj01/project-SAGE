# Chunk header and cross-encoder reranking

Date: 2026-12-04. Size: a project. Stage 1 is designed here in build detail; stages 2 and 3 are
fixed only as far as stage 1 must leave room for them.

| Stage | What | When |
|---|---|---|
| 1a | A structured header on every chunk (report identity + pages), embedded with the chunk | now |
| 1b | Cross-encoder reranking (MiniLM) of the vector top 20, reading header + body, with an on/off switch | now, measured separately from 1a |
| 2 | STARS section path in the header (impact area > credit > indicator) | next, measured on its own |
| 3 | BM25 candidates for the reranker | only if a test shows the vector top 20 missing answers |

## Why

Queries that name the institution miss answers in chunks that don't. "what was the electricity
usage" finds the answer (`12,886.625`) at rank 1; "... of snhu" drops it to rank 31, "... of
southern new hampshire university" to rank 18. Every query word moves the query vector, and the
name appears in about 88 of 372 chunks (mostly narrative), while the form tables that hold the
numbers never say it: the whole report is implicitly about SNHU.

In the eval, 6 of the 7 misses name SNHU; with the name removed, all 6 land in the top 3. So
D-013's "vector search ranks number lookups poorly" is mostly this name effect.

A second, smaller problem: everyday wording that doesn't match the report's terms ("online" vs
"distance education", "heating" vs "stationary combustion") is missed even without a name.

Both matter more for Pipeline 2: draft claims almost always name SNHU and use their own wording,
and a retrieval miss becomes "No source found" on a correct claim, i.e. a false alarm
(false-alarm rate is a success measure). The score can't flag the miss: the wrong top result
scored 0.58, above the 0.50 the right answer scores when it is found.

## Goals, non-goals, anti-goals

- Goal: retrieval finds the answer whether a query says "SNHU", "Southern New Hampshire
  University", or neither, in report wording, everyday wording or claim form.
- Goal: one standard header structure for every chunk of every report, the single source for the
  embedded header, the stored metadata, the reranker's input and (later) citations.
- Goal: the reranker can be switched off by a setting, and its effect measured on its own.
- Goal: BM25 can be added later without changing the header, the store layout, the API, the
  frontend or the eval.
- Non-goals (stage 1): section path, BM25, showing header fields in the UI, server sizing.
- Anti-goals: changing stored or displayed chunk text (snippets and the eval's verbatim answer
  check see the body exactly as today); a chunk embedded without its header; an index that
  silently keeps stale headers after `reports.yaml` changes; a result list whose shown score
  disagrees with its order.

## What the tests show

In-memory comparison on SNHU_STARS_2026, top 5, nothing written to the index (throwaway script,
like D-013). Two question sets: the 16 eval questions (report wording) and 21 new ones in
everyday wording and claim form, mixing "SNHU", the full name and no name. The header used:
`Southern New Hampshire University (SNHU) | STARS Report | February 2026`.

| System | Report wording (16): hit@3 / MRR | Everyday + claims (21): hit@3 / MRR | Time per query |
|---|---|---|---|
| Vector (today) | 56% / 0.42 | 43% / 0.36 | ~0.1 s |
| Vector + header | 94% / 0.77 | 81% / 0.81 | ~0.1 s |
| BM25 + header | 81% / 0.77 | 48% / 0.41 | fast |
| Hybrid (rankings merged) + header | 94% / 0.88 | 71% / 0.68 | fast |
| Vector + header, top 20 reranked by: | | | Apple GPU / CPU |
| - ms-marco-MiniLM-L-6-v2 (23M) | 100% / 0.92 | 90% / 0.79 | 0.07 s / 0.16 s |
| - bge-reranker-base (278M) | 94% / 0.85 | 76% / 0.76 | 0.49 s / 0.92 s |
| - **bge-reranker-v2-m3 (568M)** | **100% / 0.96** | **95% / 0.91** | 1.95 s / 3.29 s |
| - Qwen3-Reranker-0.6B | 81% / 0.61 | 86% / 0.79 | 5.0 s / not run |
| Hybrid pool (20 + 20) + bge-reranker-v2-m3 | 100% / 0.96 | 95% / 0.91 | 3.1 s / not run |

What this shows:

1. The header is the biggest single fix, on both sets, at no cost per query.
2. BM25 alone and the plain hybrid only do well on report wording. On everyday wording they are
   worse than vector + header, because BM25 can't match "usage" to "consumption".
3. bge-reranker-v2-m3 fixes the wording misses the header can't: every everyday/claim answer is in
   its top 5.
4. Adding BM25 to its candidates changed nothing on either set and doubled the time.
5. MiniLM is nearly free and lifts report wording a lot, but barely changes everyday wording.
   bge-reranker-base is worse than no reranker on everyday wording. Qwen3-Reranker-0.6B (scored
   with its model card's yes/no prompt) is worse and slower than bge-reranker-v2-m3.
6. With the header alone, one everyday question drops out of the top 5 ("What are the
   university's emissions from purchased electricity?", rank 2 -> beyond 5) and two report
   questions slip within it. bge-reranker-v2-m3 brings the first back to rank 4.
7. The relevance gap widens with the header (three relevant/unrelated pairs: 0.43 -> 0.51,
   0.45 -> 0.57, 0.39 -> 0.44), so a shared header does not blur scores.
8. Reranking cost with bge-reranker-v2-m3: ~2 s per query on Apple GPU, ~3.3 s on CPU (4 threads,
   20 candidates), so ~30 s of reranking per 10-claim draft on CPU before any concurrency. Fine
   for the demo; the plan's design load (50 users x 10 claims) needs the plan's 8-bit
   quantization, batching or MiniLM tested before the server sizing holds.

Answers out of 21 everyday + claim questions, header on, top 20 reranked:

| | At #1 | Top 3 | Top 5 |
|---|---|---|---|
| No reranker | 17 | 17 | 17 |
| MiniLM | 15 | 19 | 19 |
| bge-reranker-v2-m3 | 18 | 20 | 21 |

MiniLM's two misses are the hardest wording mismatches ("classes only online" vs "distance
education", "heating buildings" vs "stationary combustion"); v2-m3 finds both. On report wording
MiniLM is close to v2-m3 (14 vs 15 of 16 at #1, all in the top 3).

Caveats: one report, 37 questions; the everyday questions were written after reading the report,
so they are still not real draft text.

**Decision (Samrat):** MiniLM is the default reranker for now: ~20x cheaper than v2-m3 (0.16 s vs
3.3 s per query on CPU), accepting the two known misses. v2-m3 stays one setting away. Reranking
can be switched off entirely.

## Approaches

1. **Structured header on every chunk, embedded with it, plus cross-encoder reranking**
   (picked). The header fixes the name pull; the cross-encoder fixes wording mismatches and
   ordering. Each is measured on its own (the reranker is a setting).
2. **Header only, reranker in a later stage** (rejected). The reranker's gain is measured and
   large, and a setting gives separate measurements without a separate stage.
3. **Hybrid (vector + BM25)** (deferred to stage 3, only if needed). Without the header both
   halves follow the name (full-name query: BM25 rank 48). With the header, a plain merge loses
   to vector + header on everyday wording, and BM25 candidates add nothing once the reranker runs.
4. **Report fields in metadata only** (rejected as the fix). Chroma ranks by vector distance only;
   metadata filters and labels but never reorders. Filtering on `source` already happens in the
   eval and the misses remain. Metadata is still written (below), for filtering and citations.
5. **Strip institution names from queries** (rejected). Fixes the 6 misses but hurts cover-page
   questions (overall score rank 3 -> 9) and needs a name list kept up to date.

## Stage 1a: chunk header

### Data structure (`schemas.py`)

```python
class ReportInfo(BaseModel):       # one per report, from config/reports.yaml
    source: str                     # "SNHU_STARS_2026" (PDF stem)
    institution: str                # "Southern New Hampshire University"
    short_name: str | None = None   # "SNHU"
    title: str                      # "STARS Report"
    date: date                      # 2026-02-26 (date submitted / published)

class ChunkHeader(BaseModel):      # one per chunk
    report: ReportInfo
    section: list[str] = []         # outermost first; filled in stage 2
    pages: list[int] = []           # PDF page numbers the chunk covers, from Docling provenance

    def render(self) -> str: ...    # the standard header text (below)
    def metadata(self) -> dict: ... # flat scalars for Chroma (below)

class Chunk(BaseModel):
    id: str
    source: str
    chunk_index: int
    header: ChunkHeader             # required: no chunk without a header
    text: str                       # body, exactly as today

    def search_text(self) -> str:   # header.render() + "\n\n" + text
    def metadata(self) -> dict: ... # source, chunk_index + header.metadata()
```

### Rendered header

```
Southern New Hampshire University (SNHU) | STARS Report | February 2026
```

Stage 2 adds a second line, e.g. `Energy & Climate > Energy Use > Energy consumption per square
meter`. Rules for `render()`:

- Both name forms when `short_name` is set: `Institution (SHORT)`.
- No numbers except the year: month and year only, no section codes like `OP 5.1`. A number
  stamped on every chunk is noise for matching claim numbers (reranker, and BM25 if added).
- Same format for every chunk of every report; `render()` is the only place it is built.

### Stored metadata (Chroma, flat scalars only)

| Key | Example | Purpose |
|---|---|---|
| `source`, `chunk_index` | as today | as today |
| `institution` | `Southern New Hampshire University` | filtering |
| `short_name` | `SNHU` (omitted when unset) | filtering |
| `report_title` | `STARS Report` | filtering, citations |
| `report_date` | `20260226` (int) | date-range filters (Chroma compares numbers only), "outdated" checks |
| `page_start`, `page_end` | `176`, `176` (omitted when unknown) | citations |
| `header` | the exact rendered header string | the reranker's input (header + body) and any later BM25 index, rebuilt from the store; detecting header changes at ingest |

Stage 2 adds `section` (path joined with ` > `) and any section codes.

### Report entries (`config/reports.yaml`, committed)

```yaml
SNHU_STARS_2026:
  institution: Southern New Hampshire University
  short_name: SNHU
  title: STARS Report
  date: 2026-02-26    # date submitted, from the cover page
```

Setting `paths.reports` (field in `config.py`, entry in `settings.yaml`). A report with no entry
stops ingest, before Docling runs, with an error naming the source id and the file to edit.

### Ingest flow

1. Look up the report's `ReportInfo` (error if missing).
2. Chunk as today; the chunker also collects each chunk's PDF pages from Docling provenance and
   carries them through packing (a packed chunk covers the union of its pieces' pages). The
   chunker returns `Chunk`s with their `ChunkHeader`. Chunk boundaries don't change: the token
   limit counts the body only.
3. Embed `chunk.search_text()`; store `chunk.text` as the document and `chunk.metadata()`.
4. Skip re-embedding only when the stored ids, texts and metadata all match the fresh chunks
   (all metadata, not just the `header` string: the header shows month and year, so a corrected
   day would otherwise leave a stale `report_date`). An edit to `reports.yaml` or a chunking
   change then re-embeds on a normal `ingest`; `--force` remains for changing the embedding model.

## Stage 1b: cross-encoder reranking

- New package `reranking/` with a cross-encoder reranker (sentence-transformers `CrossEncoder`):
  given a query and texts, returns one relevance score per text. Wired in `factory.py`
  (`build_reranker`, returning nothing when switched off); the retriever never imports it directly.
- Settings, new section `reranking` (fields in `config.py`, entries in `settings.yaml`):
  - `enabled: true`: the switch. `false` means plain vector + header search, and the reranker
    model is never loaded. Env override: `SUSTAINCHECK_RERANKING__ENABLED=false`.
  - `model_name: cross-encoder/ms-marco-MiniLM-L-6-v2`. `BAAI/bge-reranker-v2-m3` is the
    documented more accurate option (~20x slower on CPU).
  - `candidates: 20`, `device: null` (auto, as for embedding), `batch_size: 16`.
- Retriever: with a reranker, fetch `candidates` results from the store (same `source` filter),
  score `header + "\n\n" + text` for each, order by that score, return the top k. Without one,
  exactly as today.
- `SearchResult` gains `rerank_score: float | None` (None when off) and `header: str | None` (the
  stored header, so the retriever can rebuild the reranker's input; the UI ignores it for now).
  `score` keeps meaning cosine similarity, so the eval's relevance gap and any later threshold
  keep their meaning.
- CLI: `search` and `eval` get a `--no-rerank` flag (one run without reranking, whatever the
  setting says), so header-only numbers can be measured without editing settings.
- API: the reranker is built once in the lifespan with the retriever when `enabled`;
  `/api/search` returns the new fields. MiniLM adds ~0.1-0.2 s per search and ~0.1 GB of memory.
  No per-request switch in the API or UI for now.
- Frontend: `types.ts` mirrors the new fields; the result card shows `rerank_score` when present
  ("Relevance to your query, from the reranker") and `score` otherwise, so the shown score always
  matches the order.
- Tests: a fake reranker (deterministic, no model download), like the fake embedder: order follows
  reranker scores, `score` stays cosine, k results come back, the reranker receives header + body.

## Eval and acceptance

- `KnownAnswer` gets an optional `kind`: `report` (report wording, default), `everyday` (everyday
  wording) or `claim` (a draft-style statement). `sustaincheck eval` prints hit@1/3/5 and MRR per
  kind as well as overall. Add the 21 everyday and claim questions from the tests above to
  `config/eval_questions.yaml`.
- Order: the eval changes go in first and stay whatever happens. Then three runs:
  1. baseline: the current index, before any ingest with headers;
  2. header only: after ingest with headers, `eval --no-rerank`;
  3. header + reranker: `eval`.
- Keep rule (my call), applied to 1a (run 2 vs run 1) and to 1b (run 3 vs run 2):
  - Two groups: the 16 report-wording questions, and the 21 everyday + claim questions pooled
    (per-kind numbers are printed but too small to judge alone).
  - Keep if, in both groups, MRR goes up and hit@3 doesn't go down. Every answer that leaves the
    top 5 is listed in the decision entry with the reason.
  - Relevance gap and self-retrieval are reported, not gates. A drop in the relevance gap is
    recorded: Pipeline 2's "No source found" may lean on scores.
  - (An earlier draft also required that no answer leave the top 5. The in-memory test has one
    that does with the header alone, while that group's hit@3 goes 43% -> 81%; that rule would
    revert stage 1a on a single question.)
- 1a and 1b are separate units: either can be reverted without the other (1b off =
  `reranking.enabled: false`).

## Stage 2 (section path): constraints only

- Docling's heading for every STARS chunk is just the nearest field label, already in the body.
  The hierarchy has to come from STARS-specific rules: impact area (a heading followed by "Points
  Earned ... Points Available ..."), credit (a plain text line just before "Criteria", e.g.
  "Energy Use"), indicator (a heading like `5.1 ...`), and the credit code only at the end of each
  indicator ("Points earned for indicator OP 5.1:"). The reporting part has no `5.2` heading, so
  the rules must advance on the "Points earned" line.
- Packing must stop at section boundaries so each chunk has one section. This changes chunking,
  so stage 2 is measured on its own.
- Other report types fall back to Docling's heading path when it has more than one level.

## Stage 3 (BM25, only if needed): rules stage 1 must keep possible

1. One searchable text: a BM25 index reads `header + body`, the same text that is embedded and
   reranked, rebuilt from the store's `header` metadata + document. No second ingest path.
2. No stray numbers in the header (above).
3. BM25 candidates join the reranker's candidates behind the same `search()` signature, chosen in
   `factory.py` by a setting, off by default. CLI, API, frontend and eval don't change.
4. `SearchResult` fields keep their meaning; a keyword score would be a new field.
5. It ships only if a test shows answers the vector top 20 misses, and the everyday and claim
   questions don't get worse.

## Docs to update

DECISIONS D-017 (header structure, the corrected reading of D-013) and D-018 (cross-encoder
reranking, model choice and cost), PROGRESS log, CLAUDE.md (architecture: `reranking/`, schemas,
chunker; eval baseline; the ingest skip rule replacing the `--force` gotcha for chunking changes;
`--no-rerank`), `docs/pipeline.svg` (Embed box: header + body; reports.yaml as an input; the
reranker stage built, not dashed).

## Left to the builder

Function and module names beyond those above, test layout, how pages are read from Docling
provenance, log messages.
