# Retrieval comparison: setup

## Goal

Does SustainCheck's retrieval pipeline (vector search + cross-encoder rerank) find the right
evidence for sustainability claims as well as Claude searching the source report itself? One
report (SNHU STARS 2026), one test set, one run.

## Data

`Fact Checker MVP Test Set.xlsx`, sheet "Test Set", 45 rows (Q01-Q45). Columns used: `id`, `claim`,
`expected_verdict`, `claim_difficulty`, `chunk_id` (gold, `|`-joined for multi-chunk claims). The
`user _uery` column (sic) was never read or used — queries are the `claim` text only, per the
task brief.

- 37 claims have a gold `chunk_id` ("holds up" / "needs a fix", plus Q43/Q44 which are
  "source not found" but still carry a `chunk_id` — see below).
- 8 claims (Q23-Q30) have no `chunk_id`: fabricated claims with nothing in the report ("source not
  found", no partial evidence).
- 13 of the 37 gold claims have more than one gold chunk.
- Q43 and Q44: `expected_verdict` is "source not found" (because one sub-claim in each — a $500k
  budget figure, a 2030 emissions-halving plan — has no source), but the *other* sub-claim does
  have a real, findable chunk. They are kept in the 37-claim gold set (their chunk_id supports
  part of the claim) and the no-source analysis is run once excluding them and once including
  them as negatives, per the task brief.
- Report text for arm C: `data/processed/SNHU_STARS_2026.json` (cached Docling parse), dumped to a
  flat text file (narrative text items tagged `[pN]` by page, tables rendered as pipe-delimited
  grids with their page) for Claude to read/grep.
- Chunk text for scoring and for arm D's candidates: the live Chroma collection, via
  `sustaincheck.factory.build_store(get_settings())` — the same store `sustaincheck ingest`
  already populated (372 chunks for `SNHU_STARS_2026`; not re-ingested).

## Arms

- **A — vector only.** `sustaincheck`'s retriever with `reranking.enabled=false`
  (`without_reranking()` from `config.py`), `top_k=5`, queried with the claim text.
- **B — vector + rerank.** The default pipeline (MiniLM cross-encoder over the vector top 20),
  `top_k=5`, same queries.
- **C — Claude searches the report.** No vector store, no embeddings, no retriever: only the page-
  tagged report dump. Up to 3 verbatim quotes + page numbers per claim, or `NONE`.
- **D — Claude given SustainCheck's retrieval.** For each claim, only arm B's top-5 chunk *texts*
  (no ids, no scores) — same output shape as C, but without page numbers (none were given) and
  without the report dump.

`run_experiment.py run` produces `claims_only.csv`, `a_results.json`, `b_results.json` in one
pass (it loads the xlsx to pull `id`/`claim`, then immediately writes `claims_only.csv` before
doing anything else with the gold columns). `run_experiment.py prep-d --out <path>` then pulls arm
B's top-5 chunk ids out of `b_results.json`, looks up their stored text via the Chroma store, and
writes `{claim_id: [text, ...]}` with ids and scores stripped — the file arm D reads.

## Blinding: what the brief asked for, and what actually happened

The brief's blinding procedure assumes one agent that built the pipeline, then separately answers
C and D from `claims_only.csv` alone, without having looked at `chunk_id` / `evidence_quote`. That
didn't hold here: the agent that wrote `run_experiment.py` had already read the full xlsx —
every `chunk_id` and `evidence_quote` — while exploring the data to understand the schema, before
`claims_only.csv` existed. Answering arms C and D itself at that point would not have been a
blinded result at all.

**Fix actually used:** arms C and D were answered by a separate subagent, spawned fresh with no
access to this conversation and therefore no exposure to any gold data. It was given exactly three
inputs — `claims_only.csv` (id + claim only), the page-tagged report dump (arm C), and the
stripped top-5 texts from arm B (arm D) — and explicit instructions never to open the xlsx or any
results/metrics file. It wrote `c_answers.json` and `d_answers.json` directly. This is procedural
blinding, not enforced by a technical barrier (the subagent could in principle have ignored the
instruction and gone looking), but it is a real separation between the agent that saw the gold and
the agent that produced the evidence — stronger than "the same agent, trusting its own memory,"
which is what the original brief could offer. The orchestrating agent (which had seen the gold)
did the scoring afterward, which is fine: scoring necessarily needs the gold, and happened only
after both answer files existed.

Order actually followed: (1) write `claims_only.csv`; (2) run A and B, save their results;
(3) hand off `claims_only.csv` + report dump + arm-B texts to the fresh subagent, which produced
`c_answers.json` / `d_answers.json` with no access to gold; (4) load the gold and score all four
arms (`run_experiment.py score`).

## Metric definitions

- **hit@n**: for a gold-labeled claim, any gold chunk id appears in the arm's top n. For A/B, "top
  n" is rank order from the retriever. For C/D, "top n" is the order the quotes were given — a
  quote counts as the chunk(s) whose stored text contains it, whitespace/case-normalized
  substring match (see "quote matching" below). C/D give at most 3 quotes, so hit@5 is identical
  to hit@3 for those two arms by construction.
- **MRR**: mean of 1/rank-of-first-gold-hit (0 if none).
- **full-gold recall@5**: for the 13 multi-chunk claims only, whether *every* gold chunk was found
  (in A/B's top 5, or among any of C/D's matched quotes).
- **precision@5** (A/B only): fraction of the 5 returned chunks that are in the gold set.
- **fabricated-quote rate** (C/D): fraction of all quotes given across the 37 gold claims that
  don't verbatim-match (normalized) any stored chunk text at all.
- **wrong-evidence rate** (C/D): fraction of quotes that do match a real chunk, but one outside
  that claim's gold set.
- **no-source claims** (Q23-Q30, and separately with Q43/Q44 folded in as negatives): for A/B,
  the top-1 cosine score distribution vs. gold claims' top-1 score, miss/false-positive rate and
  accuracy at a sweep of thresholds; for C/D, the share answered `NONE` (abstention accuracy).
- **wrongful-NONE rate** (C/D): share of the 37 gold claims wrongly answered `NONE`.
- 95% CIs for hit@3 and MRR: bootstrap over claims (2000 resamples), reported because n≈37 is
  small enough that arm differences can be within noise.

### Quote matching detail (found during scoring, not anticipated in the brief)

Docling renders a table value as `field:\n- 40.0` in the chunk text actually stored and embedded
(the stored text comes from `HybridChunker.contextualize()`, which markdown-formats some fields as
list items), but the raw text dump arm C read from `doc["texts"]` has no leading `-`. A literal
whitespace/case-normalized substring match therefore flagged several of arm C's genuinely correct,
verbatim-from-the-report quotes as "fabricated" purely because of that `- ` artifact. `normalize()`
in `run_experiment.py` strips a leading `-\s+` at the start of a line before comparing, which fixed
this (confirmed by hand for the Q07/Q16/Q31/Q36 cases it affected). Arm D is unaffected: its
quotes are copied straight from the same stored chunk text used for scoring, dash and all.

## Known limitations

- One report, one run. No repeated trials, no second report.
- Same overall agent built the pipeline and oversaw scoring; only arms C/D's answers came from a
  genuinely separate (fresh, ungold) agent. Results on this single report may not generalize to
  SNHU's other reports or to a differently-structured source document.
- Gold `chunk_id`s were built by matching each `evidence_quote` against the ingested chunks by
  text, by hand, before this experiment — not re-derived here. A few claims needed a judgment call
  about which of several near-duplicate or adjacent chunks was "the" gold chunk, given STARS's
  template repetition across sibling credits (see D-013 in the main project): Q22, Q36, Q41, Q45.
- The wrong-evidence / fabricated-quote split for C/D depends on substring matching against
  current chunk text; it is accurate to how chunks are stored today, but would need re-checking
  after a re-chunk.
- Q43/Q44's dual nature (part "holds up", part "source not found") makes "abstention accuracy" and
  "wrongful-NONE" ambiguous for them specifically — both passes of the no-source analysis are
  reported so the reader can judge either way.
- Arm D's candidates are capped at whatever arm B retrieved; if B missed the right chunk entirely,
  D cannot recover it even by reading carefully — D measures "how well can Claude use what
  retrieval already found," not "how well would Claude do with the whole report."
