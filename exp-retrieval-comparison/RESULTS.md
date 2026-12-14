# Retrieval comparison: results

Setup, blinding, and metric definitions: `SETUP.md`. Raw numbers: `metrics.json`,
`per_claim_results.csv`. n = 37 gold-labeled claims (8 "source not found" claims analysed
separately below), 13 of the 37 have more than one gold chunk.

**A** = vector only · **B** = vector + MiniLM rerank (SustainCheck's default) · **C** = Claude
reading the full report dump · **D** = Claude reading only arm B's top-5 chunks

## Summary

| Metric | A (vector) | B (vector+rerank) | C (Claude, full report) | D (Claude, B's top-5) |
|---|---|---|---|---|
| hit@1 | 56.8% | 73.0% | 97.3% | 78.4% |
| hit@3 | 73.0% | 81.1% | 100% | 83.8% |
| hit@5 | 75.7% | 83.8% | 100%¹ | 83.8%¹ |
| MRR | 0.642 | 0.768 | 0.986 | 0.811 |
| hit@3, 95% CI | [59.5%, 86.5%] | [67.6%, 91.9%] | [100%, 100%]² | [70.3%, 94.6%] |
| MRR, 95% CI | [0.505, 0.779] | [0.631, 0.890] | [0.959, 1.0]² | [0.676, 0.919] |
| full-gold recall@5 (13 multi-chunk claims) | 38.5% | 46.2% | 69.2% | 46.2% |
| precision@5 | 18.4% | 20.5% | n/a | n/a |
| fabricated-quote rate | n/a | n/a | 0%³ | 0% |
| wrong-evidence rate | n/a | n/a | 5.4% | 19.6% |
| wrongful-NONE rate (on the 37 gold claims) | n/a | n/a | 0% | 8.1% |
| mean latency/claim | 0.98s | 1.83s | manual, untimed | manual, untimed |

¹ C and D give at most 3 quotes, so hit@5 is identical to hit@3 for them by construction — not a
real ceiling effect.
² Zero misses in 37 claims gives a degenerate (zero-width) bootstrap interval; read this as "no
errors in this sample," not as a provable zero error rate going forward.
³ Only after fixing a quote-matching artifact — see "Quote matching detail" in SETUP.md. Four of
arm C's quotes were copied correctly from the report but initially looked fabricated because the
stored chunk text renders the same table value with a leading `- ` that the raw page dump lacks.

### By expected verdict (n)

| | holds up (16) | needs a fix (19) | source not found (2, Q43/Q44) |
|---|---|---|---|
| A | 81.3% | 68.4% | 50.0% |
| B | 93.8% | 68.4% | 100% |
| C | 100% | 100% | 100% |
| D | 93.8% | 73.7% | 100% |

### By claim difficulty (n)

| | easy (6) | medium (12) | hard (19) |
|---|---|---|---|
| A | 100% | 33.3% | 89.5% |
| B | 100% | 66.7% | 84.2% |
| C | 100% | 100% | 100% |
| D | 100% | 66.7% | 89.5% |

The "medium" claims are the worst case for both A and B, worse even than "hard" — all 12 are
single precise-number lookups (percentages, counts, kWp, tons), the same category the project's
own eval has flagged before (D-013/D-017 in the main repo) as the weak point for vector search on
this report. "Hard" claims, despite being compound or oddly-phrased, often still name "SNHU" and
land near the report's cover-page-style chunks, which the chunk header (D-017) was built to help
with.

## No-source claims (Q23-Q30)

A and B always return 5 chunks even when nothing in the report is relevant, so there's no natural
"no source" signal from them beyond score. Two passes: Q23-Q30 only (true negatives, n=8), then
with Q43/Q44 folded in as negatives too (n=10) — Q43/Q44 have real evidence for part of their
claim but are labeled "source not found" overall (see SETUP.md).

| | Q23-Q30 only | + Q43/Q44 |
|---|---|---|
| A: mean top-1 cosine, gold claims | 0.692 | 0.693 |
| A: mean top-1 cosine, no-source claims | 0.624 | 0.633 |
| A: best-threshold accuracy | 84.4% (t=0.55; 0% miss, 88% false-positive) | 80.0% (t=0.55) |
| B: mean top-1 cosine, gold claims | 0.666 | 0.666 |
| B: mean top-1 cosine, no-source claims | 0.599 | 0.613 |
| B: best-threshold accuracy | 86.7% (t=0.50; 0% miss, 75% false-positive) | 82.2% (t=0.50) |
| C: abstention accuracy | 100% | 80% |
| D: abstention accuracy | 100% | 80% |

The cosine gap between "has a real answer" and "doesn't" is real but small (~0.07, in the same
range as the project's relevance-gap sanity check), so a single cosine threshold is a weak
classifier either way: even its best accuracy (87%) comes by accepting an 75-88% false-positive
rate at zero misses, or trading misses for fewer false positives further down the table (full
sweep in `metrics.json`). This is the strongest argument in this experiment for a dedicated
"no source found" step rather than a bare score cutoff. C and D abstained correctly on every true
no-source claim; the two "misses" on the second pass are Q43/Q44, where not abstaining was
arguably the more useful behavior (they did find the real partial evidence) — not a model failure
so much as a mismatch between this metric and what those two claims actually test.

## Where arms disagree (hit@3)

12 of 37 gold claims split the arms. Full detail in `per_claim_results.csv`.

| Claim | A | B | C | D | Gold |
|---|---|---|---|---|---|
| Q06 — cut scope 1&2 emissions ~61% vs 2019 | ✗ | ✓ | ✓ | ✓ | chunk_177 |
| Q08 — 24 of 29 depts offer a sustainability course | ✗ | ✗ | ✓ | ✗ | chunk_17 |
| Q09 — ~2/3 of students commute sustainably | ✗ | ✓ | ✓ | ✓ | chunk_244 |
| Q12 — cut scope 1&2 emissions 75% (false) | ✗ | ✓ | ✓ | ✓ | chunk_177 |
| Q13 — diverts >45% non-hazardous waste (false) | ✗ | ✓ | ✓ | ✓ | chunk_237 |
| Q15 — ~20% energy from renewables (false) | ✗ | ✗ | ✓ | ✗ | chunk_166 |
| Q18 — half of employees commute sustainably (false) | ✗ | ✗ | ✓ | ✗ | chunk_245 |
| Q19 — achieved carbon neutrality (false) | ✗ | ✗ | ✓ | ✗ | chunk_261 |
| Q34 — waste/food claim (3 sub-facts) | ✗ | ✗ | ✓ | ✓ | chunk_195 \| 237 \| 238 |
| Q35 — commute split (2 sub-facts) | ✓ | ✗ | ✓ | ✗ | chunk_244 \| 246 |
| Q38 — cogen + rainwater (2 sub-facts) | ✓ | ✗ | ✓ | ✗ | chunk_150 \| 165 |
| Q44 — scope 3 commuting emissions value | ✗ | ✓ | ✓ | ✓ | chunk_173 |

Pattern: almost every disagreement is a precise-number or percentage claim (Q06, Q09, Q12, Q13,
Q15, Q18, Q44) or a multi-fact compound claim (Q34, Q35, Q38) — exactly the categories flagged
above and in the project's own eval history. C gets every one of these right; A and B split, with
B ahead of A on single-number claims but occasionally behind on compound ones (Q35, Q38) where the
reranker's top 5 doesn't cover every sub-claim's chunk even when the plain vector top 5 happens to.

## Conclusions

1. **Reranking (B) is a clear, consistent improvement over vector-only (A)** on this test set —
   every single metric moves the same direction (hit@1 +16pp, hit@3 +8pp, MRR +0.13) — but the
   two arms' 95% confidence intervals overlap substantially (hit@3: [59%,87%] vs [68%,92%]), so
   with only 37 labeled claims this run alone can't rule out noise as the explanation for the
   *size* of the gap, only its direction, which matches the much larger eval suite already in the
   main repo (D-018).

2. **On this one report, Claude searching the report itself (C) beats SustainCheck's retrieval
   pipeline (B) on every retrieval metric** — hit@3 100% vs 81%, MRR 0.99 vs 0.77, full multi-fact
   recall 69% vs 46% — and the gap is outside B's confidence interval on hit@3. This is the
   headline finding of this experiment, and it should not be downplayed: for finding the right
   passage in a single ~400-chunk, well-structured report, an agent with grep and page numbers
   outperformed the embedding + rerank pipeline built for this purpose.

3. **Retrieval still does the real work when Claude doesn't get to see the whole report.** Arm D
   — Claude limited to retrieval's own top-5 — tracks B closely on hit@3/MRR and inherits its
   misses: wrong-evidence jumps to 20% and Claude wrongly said "no source" 8% of the time on
   claims that did have one, both far above arm C's numbers. Retrieval's ceiling is Claude's
   ceiling once the report itself isn't available; a better retriever (or a bigger top-k) would
   likely move D more than it would move C.

4. **The case for keeping retrieval anyway is an argument, not something this experiment
   measured**: it's deterministic and cheap per query (under 2s here, no LLM call), its citations
   are mechanically checkable against the vector store rather than trusted from an LLM's reading,
   and it's the only approach of the four that scales past "one report that fits in an agent's
   reading budget" — SNHU's sustainability program will eventually span many reports and years,
   and arm C's approach (read everything, every time) gets more expensive and slower exactly as
   that happens, where B's cost per query stays flat.

5. **The weak point for both A and B is precise numbers, not general retrieval.** Every arm/claim
   disagreement traces back to either a single-number lookup or a compound claim spanning several
   chunks — both are exactly the gaps the project's own design docs and decision log already
   called out (D-013, D-017), not a new failure mode this experiment discovered. That argues for
   prioritizing the facts-table/structured-number idea already in the plan over further retrieval
   tuning.

A D-entry for the main decision log may be worth adding to point at this comparison and its
headline finding (#2 above) — not added here since it wasn't asked for.
