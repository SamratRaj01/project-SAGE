# Project plan (digest of the proposals)

Source: `docs/Business Proposal.pdf` (v1.0, Oct 26 2026) and `docs/Technical Proposal.pdf`.
Check the PDFs for full detail.

## Goal

Staff paste a draft (web page, post, press release, award application). SustainCheck finds each
sustainability claim (numbers, dates, ratings, achievements), compares it with approved, dated SNHU
reports, and returns a verdict, the source and a suggested rewrite. It advises only; people decide.

| Verdict | Meaning |
|---|---|
| Holds up | An approved report supports it; show the source + quote |
| Needs a fix | Outdated, rounded up, or a goal stated as an achievement; suggest a correction |
| No source found | Nothing supports it; never guess |

Typical errors: outdated ("last year" two years later), rounded up (18% becomes "about 25%"),
goal stated as achievement ("committed to carbon neutral" becomes "carbon neutral"), unsupported.

## Scope

In: report library (starting with public STARS reports), claim extraction from pasted drafts,
verdicts with sources and rewrites, a paste-and-check web UI, tests on real past drafts, user guide,
handover.
Out: live link checks, staleness alerts, publishing-system integration, automatic library updates.

## Target architecture

![SustainCheck pipeline overview](pipeline.svg)

Two pipelines share one database.

1. **Build library** (when a report changes): parse (Docling/PyMuPDF, keep page numbers) and
   produce **facts** (metric, unit, period, value as printed) plus **chunks** (embedded locally).
   STARS pages have no page numbers, so cite credit + field + report date.
2. **Check draft** (per request): screen the input, run the LLM to extract claims, gather evidence,
   run the LLM per claim for a verdict, then have code verify the result.

Evidence search, in order: facts-table lookup for number/date claims, then hybrid (full-text +
vector, ~20 chunks), then an optional reranker, then the top 3-5 chunks to the LLM.

Principles:
- The LLM only finds claims, judges meaning and writes rewrites.
- Code compares numbers and dates, and verifies each quote exists in the source.
- No evidence or a failed citation check means "No source found".
- One claim per LLM call. Strict JSON output, validated against a schema. The model is swappable
  via config.
- A rewrite containing a number not in the evidence is rejected.

Target stack: frontier LLM via API (~$2 in / $10 out per 1M tokens; a model test picks the final
one), SQLite + sqlite-vec (Postgres + pgvector if multi-machine), bge embeddings, 8-bit
bge-reranker, Docker Compose on one DigitalOcean CPU-Optimized VM (8 vCPU / 16 GB, $182.50/mo).
Design load: 50 users × 10-claim drafts at once.
DB tables: reports, chunks, facts, checks, verdicts. Superseded reports are kept. Only a hash of
each draft is stored.

**The current MVP differs on purpose (basics first):** Chroma instead of sqlite-vec,
Qwen3-Embedding instead of bge, vector-only search, no facts table, no reranker.

## Security (later milestones)

Plain-text drafts only. Strip zero-width and bidi characters. Pattern rules plus a small classifier
(e.g. Prompt Guard) for injection. Max ~5,000 words. The LLM gets no tools and no secrets, and the
draft is delimited as data. Rewrites render as plain text. No login (D-016), rate limits, API key in a
secret store, hard spend limit.

## Milestones

| | Deliverable | Due |
|---|---|---|
| M1 Planning | Technical proposal, repo, starter projects, passages CSV template | Nov 22 |
| M2 Development | Sources loaded into the vector DB; claim detection + evidence retrieval; first 10 test drafts | Nov 29 |
| M3 Prototype | Verdicts + suggested fixes, "Check a draft" screen, live demo | Dec 6 |
| M4 Testing | 30+ labelled drafts, catch rate / false alarms measured, backup demo video | Dec 12 |
| M5 Handover | Final tool, user and setup guides, evaluation summary, sign-off | Dec 14 |

Status (Dec 1 2026): retrieval works on SNHU_STARS_2026. Claim detection is not started.

## Success measures

Catch rate (known errors found), false-alarm rate, time saved per draft, and reviewer agreement
with verdicts. Validation set: 30-50 claims from real past drafts with known errors.

## Open dependencies on the Sustainability team

Approved source list and conflict-precedence rule, dated internal reports (climate action plan, GHG
inventory, Highlight Report), sample past drafts, written permission for the LLM API and VM
provider, and a main contact. The proposals cite the Jan 2025 STARS report, but `data/` holds the
Feb 2026 one.
