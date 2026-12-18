# Show the passage behind a source (short design)

**Why:** a quote alone can hide context (a different year, a sub-total, a footnote). The team
wants to click a source on a claim card or an Ask answer and read the whole passage it came from.

**Approaches**
1. *Send the passage with each source* (picked). `Evidence.passage` carries the chunk body the
   quote was checked against. Always the right text, no extra request, ~1-2 KB more per source.
2. *Fetch on click* (`GET /api/chunks/{id}`). Smaller responses, but chunk ids are positions
   (`{source}_chunk_{i}`), so after a re-ingest an old id can point at a different passage.
   Needs content-based chunk matching first.

**Design**
- `Evidence.passage: str`, required, set in `verification/evidence.find_evidence` from the
  passage's `text` (the body, no header). Claim checks and answers both get it from there.
- No LLM change: the passage is added after the model replies. No paid eval needed.
- CLI text output unchanged; `--json` includes the passage.
- Frontend `EvidenceItem`: the caption becomes a button (`aria-expanded`, ▸/▾). Open, it shows
  the passage in a scrollable box with the quote wrapped in `<mark>` (first match; plain text if
  not found). Closed by default; each source toggles on its own.

**Non-goals:** neighbouring chunks, links to the PDF page, fetching by id.
