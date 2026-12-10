# Chunk Header and Cross-Encoder Reranking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every chunk carries a structured report header that is embedded with it, and search can
rerank the vector top 20 with a cross-encoder (MiniLM by default) behind an on/off switch.

**Architecture:** `ReportInfo` (per report, from `config/reports.yaml`) and `ChunkHeader` (per
chunk: report, section, pages) live in `schemas.py`. The chunker attaches headers; ingest embeds
`header + body` but stores the body, with the header fields as Chroma metadata. A new `reranking/`
package holds the cross-encoder; `factory.py` wires it into `Retriever` when
`reranking.enabled` is true.

**Tech Stack:** Python 3.11, pydantic v2, Docling (HybridChunker), sentence-transformers
`CrossEncoder`, Chroma 1.5, Typer, FastAPI, React + TypeScript (Vitest).

**Spec:** `docs/superpowers/specs/2026-12-04-chunk-stamp-design.md`

## Global Constraints

- Follow CLAUDE.md: tight comments, config only via `get_settings()`, a new setting = field in
  `config.py` + entry in `config/settings.yaml`, modules talk through `schemas.py` types, concrete
  classes wired in `factory.py`, heavy imports inside functions/constructors.
- No deprecated APIs, including ones only Pylance flags: check diagnostics on every changed file.
- Tests never load a real model (D-006): fake embedder, fake reranker, word tokenizer.
- Never commit `data/`. Eval outputs go in `data/processed/eval-*.txt` (git-ignored).
- Stored and displayed chunk text stays the body exactly as today; only the embedded text and the
  reranker's input get the header.
- Header format, exactly: `Southern New Hampshire University (SNHU) | STARS Report | February 2026`
  (`{institution} ({short_name}) | {title} | {Month YYYY}`; no numbers except the year).
- `report_date` metadata is an int `YYYYMMDD` (Chroma compares numbers only).
- Reranking defaults: `enabled: true`, `model_name: cross-encoder/ms-marco-MiniLM-L-6-v2`,
  `candidates: 20`, `device: null`, `batch_size: 16`. Reranker scores are 0-1 (sigmoid).
- `SearchResult.score` keeps meaning cosine similarity.
- Done = `make lint test` passes (plus `make web-test`, `npm --prefix frontend run lint` and
  `npm --prefix frontend run build` when `frontend/` changed).

## Review Focus

1. Several reports, one without a `reports.yaml` entry: ingest fails before Docling parses any of
   them, naming every missing source. Test in Task 4.
2. A malformed `reports.yaml` entry (e.g. `date: Feb 26 2026`): a `ValueError` naming the source,
   not a raw pydantic trace. Test in Task 2.
3. `k` larger than `candidates` (the API allows k up to 50): the reranker considers
   `max(k, candidates)`, so k results still come back. Test in Task 6.
4. An index ingested before headers existed (no `header` metadata) searched with reranking on:
   reranks the body alone, no crash. Test in Task 6.
5. Reranking switched off (`enabled: false` or `--no-rerank`): the cross-encoder is never
   constructed, so no download and no memory cost. Test in Task 6.

---

### Task 0: Branch

- [ ] **Step 1:** `git switch -c chunk-header-rerank`
- [ ] **Step 2:** Commit the spec and this plan.

```bash
git add docs/superpowers/specs/2026-12-04-chunk-stamp-design.md docs/superpowers/plans/2026-12-04-chunk-header-rerank.md
git commit -m "docs : chunk header and reranking design and plan"
```

### Task 1: Eval by question kind, 21 new questions, baseline run

**Files:**
- Modify: `src/sustaincheck/schemas.py` (`KnownAnswer`)
- Modify: `src/sustaincheck/evaluation/retrieval_checks.py`
- Modify: `src/sustaincheck/cli.py` (`evaluate`)
- Modify: `config/eval_questions.yaml`
- Test: `tests/test_retrieval_checks.py`

**Interfaces:**
- Produces: `KnownAnswer.kind: Literal["report", "everyday", "claim"] = "report"`
- Produces: `known_answers_by_kind(retriever: Retriever, source: str, items: list[KnownAnswer], k: int = 5) -> dict[str, KnownAnswerReport]`;
  keys in order: `"all"`, then `"report"`, `"everyday"`, `"claim"` for kinds present.

- [ ] **Step 1: Write the failing tests**

```python
def test_load_known_answers_reads_kind(tmp_path):
    path = tmp_path / "q.yaml"
    path.write_text('r:\n  - question: Score?\n    answer: "53.98"\n    kind: claim\n'
                    '  - question: Date?\n    answer: "Feb"\n')
    items = load_known_answers(path)["r"]
    assert [i.kind for i in items] == ["claim", "report"]


def test_known_answers_by_kind_groups(filled):
    items = [
        KnownAnswer(question=TEXTS[0], answer="12,886.625"),
        KnownAnswer(question=TEXTS[2], answer="53.98", kind="claim"),
        KnownAnswer(question=TEXTS[1], answer="not in the report", kind="claim"),
    ]
    reports = known_answers_by_kind(filled, "r", items, k=3)
    assert list(reports) == ["all", "report", "claim"]
    assert reports["all"].total == 3 and reports["claim"].total == 2
    assert reports["claim"].hit_at[1] == pytest.approx(1 / 2)
```

Extend `test_committed_questions_file_parses`: for `SNHU_STARS_2026`, 37 questions, and the set
of kinds is `{"report", "everyday", "claim"}`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_retrieval_checks.py -q`. Expected: FAIL
  (`kind` unknown, `known_answers_by_kind` not defined).

- [ ] **Step 3: Implement** `KnownAnswer.kind` and `known_answers_by_kind` (calls
  `known_answers` per group). Add the 21 questions to `config/eval_questions.yaml` under
  `SNHU_STARS_2026`, after the existing 16, exactly:

```yaml
  - {question: "What was the electricity usage of SNHU?", answer: "12,886.625", kind: everyday}
  - {question: "How much electricity does Southern New Hampshire University use?", answer: "12,886.625", kind: everyday}
  - {question: "How much water does the university use each year?", answer: "4,151,402,773", kind: everyday}
  - {question: "How much water does each person at SNHU use?", answer: "16,298.6", kind: everyday}
  - {question: "How much energy does Southern New Hampshire University use in total?", answer: "27,252.345", kind: everyday}
  - {question: "How much of SNHU's energy is renewable?", answer: "0.2003864", kind: everyday}
  - {question: "How many students does Southern New Hampshire University have?", answer: "249,831", kind: everyday}
  - {question: "How many people work at SNHU?", answer: "4,878", kind: everyday}
  - {question: "How many SNHU students live on campus?", answer: "0.56", kind: everyday}
  - {question: "How many students take classes only online?", answer: "96.15", kind: everyday}
  - {question: "What rating did Southern New Hampshire University get in STARS?", answer: "53.98", kind: everyday}
  - {question: "What are the university's emissions from purchased electricity?", answer: "3,135.57", kind: everyday}
  - {question: "How much greenhouse gas comes from heating SNHU's buildings?", answer: "2,670.08", kind: everyday}
  - {question: "SNHU consumed 12,886 MWh of electricity.", answer: "12,886.625", kind: claim}
  - {question: "Southern New Hampshire University earned a STARS Silver rating with a score of 53.98.", answer: "53.98", kind: claim}
  - {question: "About 20% of SNHU's energy comes from renewable sources.", answer: "0.2003864", kind: claim}
  - {question: "Over 96% of SNHU students study online.", answer: "96.15", kind: claim}
  - {question: "SNHU serves nearly 250,000 students.", answer: "249,831", kind: claim}
  - {question: "Southern New Hampshire University's Scope 2 emissions were 3,135 metric tons of CO2e.", answer: "3,135.57", kind: claim}
  - {question: "SNHU's yearly water use tops 4 billion.", answer: "4,151,402,773", kind: claim}
  - {question: "Most SNHU academic departments (83%) offer sustainability courses.", answer: "82.758", kind: claim}
```

In `cli.py` `evaluate`, replace the single known-answers line with one line per group, in the
form `Known answers [all] (37): hit@1 NN%, hit@3 NN%, hit@5 NN%, MRR 0.NN`, then `[report]`,
`[everyday]`, `[claim]`; list misses once (from `"all"`), each with its kind.

- [ ] **Step 4: Run** `make lint test`. Expected: all pass.

- [ ] **Step 5: Baseline run (before any ingest with headers)**

Run: `.venv/bin/sustaincheck eval > data/processed/eval-1-baseline.txt; cat data/processed/eval-1-baseline.txt`
Expected: 372 chunks; `[report]` hit@3 56%, MRR 0.42 (the D-014 baseline); everyday/claim lines
present.

- [ ] **Step 6: Commit**

```bash
git add src/sustaincheck/schemas.py src/sustaincheck/evaluation/retrieval_checks.py src/sustaincheck/cli.py config/eval_questions.yaml tests/test_retrieval_checks.py
git commit -m "add : eval by question kind, everyday and claim questions"
```

### Task 2: Report info, chunk header, chunker attaches headers

**Files:**
- Modify: `src/sustaincheck/schemas.py`
- Create: `src/sustaincheck/ingestion/reports.py`
- Modify: `src/sustaincheck/config.py` (`PathsConfig.reports`), `config/settings.yaml`
- Create: `config/reports.yaml`
- Modify: `src/sustaincheck/ingestion/chunker.py` (`build_chunks`)
- Modify: `tests/conftest.py`, `tests/test_chunker.py`, `tests/test_store_and_retriever.py`, `tests/test_api.py`, `tests/test_retrieval_checks.py`
- Create: `tests/test_schemas.py`, `tests/test_reports.py`

**Interfaces:**
- Produces (`schemas.py`, use `import datetime as dt` and annotate `date: dt.date` to avoid the field/type name clash):
  - `ReportInfo(source: str, institution: str, short_name: str | None = None, title: str, date: dt.date)`
  - `ChunkHeader(report: ReportInfo, section: list[str] = [], pages: list[int] = [])` with
    `render() -> str` and `metadata() -> dict[str, str | int]`
  - `join_header(header: str | None, text: str) -> str`: `f"{header}\n\n{text}"`, or `text` when no header
  - `Chunk(id: str, source: str, chunk_index: int, header: ChunkHeader, text: str)` with
    `search_text() -> str` (= `join_header(self.header.render(), self.text)`) and
    `metadata() -> dict[str, str | int]` (`source`, `chunk_index` + `header.metadata()`)
- Produces (`ingestion/reports.py`):
  - `load_reports(path: Path) -> dict[str, ReportInfo]`: YAML keyed by source id; missing file -> `{}`;
    an invalid entry -> `ValueError` naming the source
  - `get_report(reports: dict[str, ReportInfo], source: str, path: Path) -> ReportInfo`: missing ->
    `ValueError` naming the source and the file
- Produces: `PathsConfig.reports: Path = Path("config/reports.yaml")` (resolved like the others)
- Produces: `DocumentChunker.build_chunks(doc: DoclingDocument, report: ReportInfo) -> list[Chunk]`
  (`source = report.source`; `pages=[]` until Task 3)
- Produces (`tests/conftest.py` fixtures): `report_info` = `ReportInfo(source="r",
  institution="Southern New Hampshire University", short_name="SNHU", title="STARS Report",
  date=dt.date(2026, 2, 26))`; `make_chunks` = callable `(source: str, texts: list[str]) -> list[Chunk]`
  giving ids `{source}_chunk_{i}` and headers from `report_info` with `source` replaced.

`ChunkHeader.metadata()` keys: `institution`, `short_name` (only if set), `report_title`,
`report_date` (int), `page_start`/`page_end` (only if pages), `section` (` > `-joined, only if
section), `header` (= `render()`). `render()` adds a second line, the ` > `-joined section, only
when `section` is non-empty.

- [ ] **Step 1: Write the failing tests** (`tests/test_schemas.py`)

```python
HEADER = "Southern New Hampshire University (SNHU) | STARS Report | February 2026"

def test_render_both_name_forms(report_info):
    assert ChunkHeader(report=report_info).render() == HEADER

def test_render_without_short_name(report_info):
    info = report_info.model_copy(update={"short_name": None})
    assert ChunkHeader(report=info).render() == (
        "Southern New Hampshire University | STARS Report | February 2026")

def test_render_adds_section_line(report_info):
    h = ChunkHeader(report=report_info, section=["Energy & Climate", "Energy Use"])
    assert h.render() == HEADER + "\nEnergy & Climate > Energy Use"

def test_header_metadata(report_info):
    assert ChunkHeader(report=report_info, pages=[177, 176]).metadata() == {
        "institution": "Southern New Hampshire University", "short_name": "SNHU",
        "report_title": "STARS Report", "report_date": 20260226,
        "page_start": 176, "page_end": 177, "header": HEADER}

def test_header_metadata_omits_unknowns(report_info):
    meta = ChunkHeader(report=report_info.model_copy(update={"short_name": None})).metadata()
    assert not {"short_name", "page_start", "page_end", "section"} & meta.keys()

def test_chunk_search_text_keeps_body(make_chunks):
    c = make_chunks("r", ["Total electricity consumption: 12,886.625"])[0]
    assert c.text == "Total electricity consumption: 12,886.625"
    assert c.search_text() == HEADER + "\n\n" + c.text
    assert c.metadata()["source"] == "r" and c.metadata()["header"] == HEADER

def test_join_header_without_header():
    assert join_header(None, "body") == "body"
```

`tests/test_reports.py`:

```python
def test_load_reports(tmp_path):
    p = tmp_path / "reports.yaml"
    p.write_text("R:\n  institution: Southern New Hampshire University\n  short_name: SNHU\n"
                 "  title: STARS Report\n  date: 2026-02-26\n")
    assert load_reports(p)["R"] == ReportInfo(source="R", institution="Southern New Hampshire University",
                                              short_name="SNHU", title="STARS Report", date=dt.date(2026, 2, 26))

def test_load_reports_missing_file_is_empty(tmp_path):
    assert load_reports(tmp_path / "nope.yaml") == {}

def test_bad_date_names_the_source(tmp_path):  # Review Focus 2
    p = tmp_path / "reports.yaml"
    p.write_text("BAD_REPORT:\n  institution: X\n  title: T\n  date: Feb 26 2026\n")
    with pytest.raises(ValueError, match="BAD_REPORT"):
        load_reports(p)

def test_get_report_missing_names_source_and_file(tmp_path):
    with pytest.raises(ValueError, match=r"NEW_REPORT.*reports\.yaml"):
        get_report({}, "NEW_REPORT", tmp_path / "reports.yaml")

def test_committed_reports_file_has_stars():
    from sustaincheck.config import Settings
    info = load_reports(Settings(_env_file=None).paths.reports)["SNHU_STARS_2026"]
    assert info.date == dt.date(2026, 2, 26) and info.short_name == "SNHU"
```

Update `test_build_chunks_ids_and_metadata` in `tests/test_chunker.py`: call
`build_chunks(_doc(), report_info)`; assert ids start `r_chunk_0`, every
`chunk.header.report == report_info`, `chunks[0].metadata()["source"] == "r"`.

- [ ] **Step 2: Run** `.venv/bin/pytest -q`. Expected: FAIL on the new tests (names not defined).

- [ ] **Step 3: Implement** the schemas, `ingestion/reports.py`, `PathsConfig.reports` +
  `paths.reports: config/reports.yaml` in `settings.yaml`, `build_chunks(doc, report)`, and
  `config/reports.yaml`:

```yaml
# One entry per report (source id = PDF file name without .pdf). Ingest stops if one is missing.
SNHU_STARS_2026:
  institution: Southern New Hampshire University
  short_name: SNHU
  title: STARS Report
  date: 2026-02-26    # date submitted, from the cover page
```

Add the `report_info` and `make_chunks` fixtures to `tests/conftest.py`, and switch every test
that builds `Chunk(...)` directly (`test_store_and_retriever.py`, `test_api.py`,
`test_retrieval_checks.py`) to `make_chunks`, keeping the same ids, sources and texts. Where those
tests embed `[c.text for c in chunks]`, keep embedding `c.text` (they test the store, not ingest).

- [ ] **Step 4: Run** `make lint test`. Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/sustaincheck/schemas.py src/sustaincheck/ingestion/reports.py src/sustaincheck/ingestion/chunker.py src/sustaincheck/config.py config/settings.yaml config/reports.yaml tests/
git commit -m "add : report info and chunk header"
```

### Task 3: PDF pages carried through chunking and packing

**Files:**
- Modify: `src/sustaincheck/ingestion/chunker.py`
- Modify: `tests/conftest.py`, `tests/test_chunker.py`

**Interfaces:**
- Consumes: `ChunkHeader.pages` (Task 2)
- Produces (`tests/conftest.py`): `WordTokenizer` moves here from `test_chunker.py` as a fixture
  `word_tokenizer` (max_tokens 40), and `_doc()` becomes the fixture `sample_doc`, in this order:
  page 1: the cover heading, `Energy`, `Total electricity consumption:` + `12,886.625`;
  page 2: `Total stationary fuel consumption:` + `14,365.72`, then `Narrative` + the 100-word text.
  The page-1 pieces and the fuel piece are ~19 words together, so packing joins them across the
  page break. Task 4 uses both fixtures.

- [ ] **Step 1: Write the failing tests**

```python
def test_pages_follow_chunks(word_tokenizer, sample_doc, report_info):
    chunks = DocumentChunker(word_tokenizer, pack=False).build_chunks(sample_doc, report_info)
    elec = next(c for c in chunks if "12,886.625" in c.text)
    assert elec.header.pages == [1]
    assert any(c.header.pages == [2] for c in chunks)

def test_packed_chunk_covers_union_of_pages(word_tokenizer, sample_doc, report_info):
    chunks = DocumentChunker(word_tokenizer, pack=True).build_chunks(sample_doc, report_info)
    assert any(c.header.pages == [1, 2] for c in chunks)

def test_no_provenance_means_no_pages(word_tokenizer, report_info):
    doc = DoclingDocument(name="x")
    doc.add_heading("Heading")
    doc.add_text(label=DocItemLabel.TEXT, text="body")
    chunks = DocumentChunker(word_tokenizer).build_chunks(doc, report_info)
    assert all(c.header.pages == [] for c in chunks)
```

Provenance in the fixture: `ProvenanceItem(page_no=n, bbox=BoundingBox(l=0, t=0, r=1, b=1), charspan=(0, len(text)))`
from `docling_core.types.doc`, after `doc.add_page(page_no=n, size={"width": 100, "height": 100})`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_chunker.py -q`. Expected: FAIL (pages empty).

- [ ] **Step 3: Implement.** Each HybridChunker chunk's pages = sorted unique
  `prov.page_no` over `chunk.meta.doc_items[*].prov[*]`. Carry `(text, pages)` pairs through
  `_pack` (a packed chunk's pages = sorted union). `chunk_texts(doc) -> list[str]` keeps working
  for the existing tests. Chunk boundaries must not change.

- [ ] **Step 4: Run** `make lint test`. Expected: all pass, including the existing pack/max-token tests.

- [ ] **Step 5: Commit**

```bash
git add src/sustaincheck/ingestion/chunker.py tests/
git commit -m "add : pdf pages on chunk headers"
```

### Task 4: Store records, ingest embeds header + body, skip rule

**Files:**
- Modify: `src/sustaincheck/schemas.py` (`SearchResult`)
- Modify: `src/sustaincheck/store/chroma_store.py`
- Modify: `src/sustaincheck/pipelines/build_library.py`
- Test: `tests/test_store_and_retriever.py`, create `tests/test_build_library.py`

**Interfaces:**
- Consumes: `Chunk.search_text()`, `Chunk.metadata()`, `load_reports`, `get_report`, `build_chunks(doc, report)`
- Produces: `SearchResult.header: str | None = None`, `SearchResult.rerank_score: float | None = None`
- Produces: `ChromaVectorStore.get_records(source: str) -> dict[str, tuple[str, dict[str, Any]]]` (id -> (document, metadata));
  `query()` fills `SearchResult.header` from metadata `header` (None if absent)
- Produces: `ingest_report(pdf_path: Path, report: ReportInfo, settings: Settings, chunker: DocumentChunker, embedder: Embedder, store: ChromaVectorStore, force: bool | None = None) -> IngestResult`
- Unchanged signature: `ingest_reports(pdf_paths, settings, chunker, embedder, store, force=None)`;
  it now loads `settings.paths.reports` and checks every source has an entry before parsing any.

- [ ] **Step 1: Write the failing tests**

Store (`tests/test_store_and_retriever.py`):

```python
def test_query_returns_header(store, fake_embedder, make_chunks):
    chunks = make_chunks("r", ["alpha", "beta"])
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    res = store.query(fake_embedder.embed_query("alpha"), k=1)
    assert res[0].header == chunks[0].header.render() and res[0].rerank_score is None

def test_get_records_roundtrip(store, fake_embedder, make_chunks):
    chunks = make_chunks("r", ["alpha"])
    store.replace_source(chunks, fake_embedder.embed_documents(["alpha"]))
    assert store.get_records("r") == {"r_chunk_0": ("alpha", chunks[0].metadata())}
```

`tests/test_build_library.py`. The cached Docling JSON stands in for the PDF, so no Docling run:

```python
@pytest.fixture
def lib(tmp_path, sample_doc, report_info, word_tokenizer, fake_embedder):
    settings = Settings(_env_file=None, paths={
        "raw_dir": tmp_path / "raw", "processed_dir": tmp_path / "processed",
        "vector_db_dir": tmp_path / "db", "reports": tmp_path / "reports.yaml"})
    settings.paths.processed_dir.mkdir(parents=True)
    sample_doc.save_as_json(settings.paths.processed_dir / "R.json")
    settings.paths.reports.write_text(
        "R:\n  institution: Southern New Hampshire University\n  short_name: SNHU\n"
        "  title: STARS Report\n  date: 2026-02-26\n")
    return SimpleNamespace(
        settings=settings, pdf=settings.paths.raw_dir / "R.pdf", doc=sample_doc,
        info=report_info.model_copy(update={"source": "R"}),
        chunker=DocumentChunker(word_tokenizer), embedder=fake_embedder,
        store=ChromaVectorStore(tmp_path / "db", collection="test"))


def _ingest(lib, info=None):
    return ingest_report(lib.pdf, info or lib.info, lib.settings, lib.chunker, lib.embedder, lib.store)


def test_ingest_embeds_header_and_stores_body(lib):
    result = _ingest(lib)
    _, docs, vecs = lib.store.get_embeddings("R")
    chunks = lib.chunker.build_chunks(lib.doc, lib.info)
    assert not result.skipped and docs == [c.text for c in chunks]
    assert np.allclose(vecs, lib.embedder.embed_documents([c.search_text() for c in chunks]))

def test_ingest_skips_when_unchanged(lib):
    _ingest(lib)
    assert _ingest(lib).skipped

def test_ingest_reembeds_when_report_date_changes(lib):
    _ingest(lib)
    later = lib.info.model_copy(update={"date": dt.date(2026, 2, 27)})  # same month in the header
    assert not _ingest(lib, later).skipped
    assert lib.store.get_records("R")["R_chunk_0"][1]["report_date"] == 20260227

def test_missing_entry_fails_before_parsing(lib, monkeypatch):  # Review Focus 1
    monkeypatch.setattr("sustaincheck.pipelines.build_library.load_document",
                        lambda *a, **k: pytest.fail("parsed before checking entries"))
    raw = lib.settings.paths.raw_dir
    with pytest.raises(ValueError, match=r"NEW_A.*NEW_B"):
        ingest_reports([raw / "R.pdf", raw / "NEW_A.pdf", raw / "NEW_B.pdf"],
                       lib.settings, lib.chunker, lib.embedder, lib.store)
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_store_and_retriever.py tests/test_build_library.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement.** `ingest_report` embeds `[c.search_text() for c in chunks]` and
  stores via `replace_source` (documents = `c.text`, metadata = `c.metadata()`). Skip only when
  `not force` and `store.get_records(source) == {c.id: (c.text, c.metadata()) for c in chunks}`.
  `ingest_reports` collects all missing sources into one `ValueError` before any parsing.

- [ ] **Step 4: Run** `make lint test`. Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/sustaincheck/schemas.py src/sustaincheck/store/chroma_store.py src/sustaincheck/pipelines/build_library.py tests/
git commit -m "add : embed chunk header at ingest, re-embed when header changes"
```

### Task 5: Re-ingest and measure the header (stage 1a), D-017

**Files:**
- Modify: `docs/DECISIONS.md`, `CLAUDE.md`

- [ ] **Step 1: Ingest without `--force`**

Run: `.venv/bin/sustaincheck ingest`
Expected: `SNHU_STARS_2026: 372 chunks, embedded` (metadata differs from the old index, so it
re-embeds without `--force`). Run it again; expected `skipped (already embedded)`.

- [ ] **Step 2: Measure**

Run: `.venv/bin/sustaincheck eval > data/processed/eval-2-header.txt; cat data/processed/eval-2-header.txt`
Expected (in-memory test): `[report]` hit@3 ~94%, MRR ~0.77; everyday + claim (pooled from the
two lines) hit@3 ~81%, MRR ~0.81. Small differences from the in-memory numbers are fine.

- [ ] **Step 3: Apply the keep rule** (spec, "Eval and acceptance") against
  `eval-1-baseline.txt`: in both groups (report; everyday + claim pooled), MRR up and hit@3 not
  down. List every answer that left the top 5. If the rule fails, stop and report the numbers to
  Samrat before reverting.

- [ ] **Step 4: Write D-017** in `docs/DECISIONS.md` (context -> decision -> consequences):
  header structure and format, `reports.yaml`, metadata keys, the skip rule replacing `--force`
  for header/chunking changes, baseline vs header numbers per group, answers that left the top 5,
  relevance gap and self-retrieval before/after, and the corrected reading of D-013 (most
  "number lookup" misses were the institution name). Supersedes the D-014 baseline numbers.

- [ ] **Step 5: Update CLAUDE.md:** architecture lines (`schemas.py`: ReportInfo, ChunkHeader;
  `ingestion/reports.py`; chunker attaches headers + pages), the eval baseline sentence, and the
  gotcha "`ingest` skips a report when its stored ids match..." -> skips only when ids, texts and
  metadata match; `--force` only for an embedding-model change; a new report needs a
  `config/reports.yaml` entry.

- [ ] **Step 6: Commit**

```bash
git add docs/DECISIONS.md CLAUDE.md
git commit -m "docs : D-017 chunk header, new eval baseline"
```

### Task 6: Cross-encoder reranker, settings switch, retriever

**Files:**
- Create: `src/sustaincheck/reranking/__init__.py` (empty), `src/sustaincheck/reranking/cross_encoder.py`
- Modify: `src/sustaincheck/config.py`, `config/settings.yaml`
- Modify: `src/sustaincheck/factory.py`, `src/sustaincheck/retrieval/retriever.py`
- Test: `tests/conftest.py` (FakeReranker), `tests/test_store_and_retriever.py`, `tests/test_config.py`, create `tests/test_factory.py`

**Interfaces:**
- Consumes: `SearchResult.header`, `SearchResult.rerank_score`, `join_header` (Tasks 2, 4)
- Produces: `CrossEncoderReranker(model_name: str, device: str | None = None, batch_size: int = 16, max_length: int = 512)`
  with `score(query: str, texts: list[str]) -> np.ndarray` (0-1: `predict(..., activation_fn=torch.nn.Sigmoid())`;
  import `sentence_transformers`/`torch` inside the class, like `Embedder`)
- Produces: `RerankingConfig(enabled: bool = True, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", candidates: int = Field(20, gt=0), device: str | None = None, batch_size: int = Field(16, gt=0))`;
  `Settings.reranking`; YAML section `reranking:` with the same values and a comment naming
  `BAAI/bge-reranker-v2-m3` as the more accurate, ~20x slower option
- Produces: `build_reranker(settings: Settings) -> CrossEncoderReranker | None` (None when not enabled);
  `build_retriever(settings, embedder=None, store=None, reranker=None)` uses `build_reranker(settings)` when `reranker` is None
- Produces: `Retriever(embedder, store, top_k: int = 5, reranker: CrossEncoderReranker | None = None, candidates: int = 20)`.
  With a reranker: fetch `max(k, candidates)` from the store, score `join_header(r.header, r.text)`,
  sort by that score descending, set `rerank_score`, return the top k. Without: as today.
- Produces (`tests/conftest.py`): `FakeReranker` (score = `float(len(text))`, so longer texts rank
  higher, independent of vector order; appends each call's `texts` list to `self.seen`) and
  fixture `fake_reranker`.
- Produces: `factory.py` imports `CrossEncoderReranker` at module level (the heavy imports stay
  inside the class), so tests can patch `sustaincheck.factory.CrossEncoderReranker`.

- [ ] **Step 1: Write the failing tests**

```python
def _fill(store, fake_embedder, make_chunks, texts):
    chunks = make_chunks("r", texts)
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    return chunks

def test_rerank_reorders_and_keeps_cosine(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["short", "a much longer chunk of text"])
    results = Retriever(fake_embedder, store, top_k=2, reranker=fake_reranker).search("short")
    assert [x.id for x in results] == ["r_chunk_1", "r_chunk_0"]
    assert results[1].score == pytest.approx(1.0, abs=1e-4)  # exact match keeps its cosine
    assert results[0].rerank_score > results[1].rerank_score

def test_reranker_sees_header_and_body(store, fake_embedder, fake_reranker, make_chunks):
    chunks = _fill(store, fake_embedder, make_chunks, ["alpha"])
    Retriever(fake_embedder, store, reranker=fake_reranker).search("alpha")
    assert fake_reranker.seen[0] == [chunks[0].search_text()]

def test_k_larger_than_candidates(store, fake_embedder, fake_reranker, make_chunks):  # Review Focus 3
    _fill(store, fake_embedder, make_chunks, [f"text {i}" for i in range(6)])
    r = Retriever(fake_embedder, store, reranker=fake_reranker, candidates=2)
    assert len(r.search("text 0", k=4)) == 4

def test_fewer_chunks_than_candidates(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["a", "b", "c"])
    r = Retriever(fake_embedder, store, reranker=fake_reranker, candidates=20)
    assert len(r.search("a", k=5)) == 3

def test_old_index_without_header_reranks_body(fake_embedder, fake_reranker):  # Review Focus 4
    class StubStore:
        def query(self, embedding, k=5, source=None):
            return [SearchResult(id="x_chunk_0", text="body", source="x", chunk_index=0, score=0.5)]
    results = Retriever(fake_embedder, StubStore(), reranker=fake_reranker).search("q")
    assert fake_reranker.seen[0] == ["body"] and results[0].rerank_score is not None

def test_no_reranker_leaves_rerank_score_empty(retriever, store, fake_embedder, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["a", "b"])
    assert all(r.rerank_score is None for r in retriever.search("a"))
```

`tests/test_factory.py`:

```python
def test_reranking_off_constructs_nothing(monkeypatch):  # Review Focus 5
    monkeypatch.setenv("SUSTAINCHECK_RERANKING__ENABLED", "false")
    monkeypatch.setattr("sustaincheck.factory.CrossEncoderReranker",
                        lambda *a, **k: pytest.fail("reranker built while off"))
    assert build_reranker(Settings(_env_file=None)) is None
```

`tests/test_config.py`: defaults `enabled is True`, `model_name == "cross-encoder/ms-marco-MiniLM-L-6-v2"`,
`candidates == 20`; `SUSTAINCHECK_RERANKING__CANDIDATES=0` raises `ValidationError`.

- [ ] **Step 2: Run** `.venv/bin/pytest -q`. Expected: FAIL on the new tests.

- [ ] **Step 3: Implement** per the Interfaces block.

- [ ] **Step 4: Run** `make lint test`. Expected: all pass. Then a real-model smoke check:
  `.venv/bin/sustaincheck search "what was the electricity usage of snhu" -k 3` downloads MiniLM
  once (~90 MB) and shows `12,886.625` in the top 3.

- [ ] **Step 5: Commit**

```bash
git add src/sustaincheck/reranking src/sustaincheck/config.py config/settings.yaml src/sustaincheck/factory.py src/sustaincheck/retrieval/retriever.py tests/
git commit -m "add : cross-encoder reranking behind reranking.enabled"
```

### Task 7: `--no-rerank` in the CLI, labelled eval output, API carries the new fields

**Files:**
- Modify: `src/sustaincheck/config.py` (helper), `src/sustaincheck/cli.py`
- Test: `tests/test_config.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `Settings.reranking`, `build_retriever` (Task 6)
- Produces: `without_reranking(settings: Settings) -> Settings` in `config.py`: a copy with
  `reranking.enabled = False`; the original is unchanged.

- [ ] **Step 1: Write the failing tests**

```python
def test_without_reranking_copies():
    s = Settings(_env_file=None)
    off = without_reranking(s)
    assert off.reranking.enabled is False and s.reranking.enabled is True

def test_search_returns_rerank_fields(store, fake_embedder, fake_reranker, make_chunks):
    chunks = make_chunks("a", ["a text 0", "a text 1"])
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    app = create_app(Retriever(fake_embedder, store, top_k=2, reranker=fake_reranker))
    with TestClient(app) as c:
        body = c.post("/api/search", json={"query": "a text 0"}).json()
    assert body[0]["rerank_score"] is not None and body[0]["header"].startswith("Southern")
```

and in the existing `client` fixture's search test: `rerank_score` is `None` for every result.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_config.py tests/test_api.py -q`. Expected: FAIL (`without_reranking` not defined).

- [ ] **Step 3: Implement.** `search` and `eval` get
  `--no-rerank` (`typer.Option("--no-rerank", help="Search without the reranker for this run.")`),
  applying `without_reranking` before `build_retriever`. `search` prints
  `#1 [0.612 | rerank 0.934] <id>` when `rerank_score` is set, today's format otherwise. `eval`
  prints first `Reranking: off` or `Reranking: on (<model_name>, top <candidates>)`.

- [ ] **Step 4: Run** `make lint test`, then
  `.venv/bin/sustaincheck search "what was the electricity usage of snhu" -k 3 --no-rerank`.
  Expected: all pass; no `rerank` in the output and no reranker loading in the log.

- [ ] **Step 5: Commit**

```bash
git add src/sustaincheck/config.py src/sustaincheck/cli.py tests/
git commit -m "add : --no-rerank for search and eval"
```

### Task 8: Frontend shows the reranker score when present

**Files:**
- Modify: `frontend/src/api/types.ts`, `frontend/src/features/search/ResultCard.tsx`
- Test: `frontend/src/features/search/ResultCard.test.tsx`

**Interfaces:**
- Consumes: API fields `header: string | null`, `rerank_score: number | null` (Tasks 4, 7)
- Produces: `SearchResult` in `types.ts` gains `header?: string | null` and `rerank_score?: number | null`.

- [ ] **Step 1: Write the failing tests**

```tsx
it('shows the reranker score when present', () => {
  render(<ResultCard result={{ ...make('hello'), rerank_score: 0.934 }} />)
  const score = screen.getByText('0.93')
  expect(score).toHaveAttribute('title', 'Relevance to your query, from the reranker (higher is better)')
  expect(screen.queryByText('0.87')).not.toBeInTheDocument()
})

it('shows similarity when not reranked', () => {
  render(<ResultCard result={{ ...make('hello'), rerank_score: null }} />)
  expect(screen.getByText('0.87')).toHaveAttribute('title', 'Similarity to your query (higher is closer)')
})
```

- [ ] **Step 2: Run** `make web-test`. Expected: FAIL on the first test.

- [ ] **Step 3: Implement** in `ResultCard.tsx` (`rerank_score != null` picks the score and title).

- [ ] **Step 4: Run** `make web-test && npm --prefix frontend run lint && npm --prefix frontend run build`. Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api/types.ts frontend/src/features/search/ResultCard.tsx frontend/src/features/search/ResultCard.test.tsx
git commit -m "add : show reranker score in search results"
```

### Task 9: Measure reranking (stage 1b), D-018, docs and diagram

**Files:**
- Modify: `docs/DECISIONS.md`, `docs/PROGRESS.md`, `CLAUDE.md`, `docs/pipeline_svg.py`, `docs/pipeline.svg`

- [ ] **Step 1: Measure**

Run: `.venv/bin/sustaincheck eval > data/processed/eval-3-rerank.txt; cat data/processed/eval-3-rerank.txt`
Expected (in-memory test): `Reranking: on (cross-encoder/ms-marco-MiniLM-L-6-v2, top 20)`;
`[report]` hit@3 ~100%, MRR ~0.92; everyday + claim hit@3 ~90%, MRR ~0.79. Also run
`eval --no-rerank` once and check it matches `eval-2-header.txt`.

- [ ] **Step 2: Apply the keep rule** to run 3 vs run 2. If it fails, stop and report to Samrat
  (the switch can be set to `enabled: false` without reverting code).

- [ ] **Step 3: Write D-018** in `docs/DECISIONS.md`: cross-encoder reranking of the vector top
  20, MiniLM default (Samrat's call: ~20x cheaper than bge-reranker-v2-m3, two known everyday
  misses), the in-memory comparison table from the spec, `reranking.enabled` and `--no-rerank`,
  measured numbers per group, cost (~0.16 s per query on CPU), BM25 deferred (no gain on top of the
  reranker in the test).

- [ ] **Step 4: Update** `docs/PROGRESS.md` (log entry for 2026-12-04 with the three eval runs;
  next up: server sizing should test bge-reranker-v2-m3 vs MiniLM on real drafts), `CLAUDE.md`
  (architecture: `reranking/cross_encoder.py`, retriever reranks when enabled; commands:
  `search ... [--no-rerank]`, `eval [--no-rerank]`; baseline sentence with the reranked numbers),
  and `docs/pipeline_svg.py`: Embed box `["Embed", "Qwen3 · header + body"]`, Find evidence box
  `["Find evidence", "vector · MiniLM rerank", "facts*"]`. Regenerate:
  `.venv/bin/python docs/pipeline_svg.py`.

- [ ] **Step 5: Final check**

Run: `make lint test && make web-test`, then `make dev` and search
"what was the electricity usage of snhu" in the browser.
Expected: all pass; `12,886.625` in the first results, each card showing a reranker score.

- [ ] **Step 6: Commit**

```bash
git add docs/DECISIONS.md docs/PROGRESS.md CLAUDE.md docs/pipeline_svg.py docs/pipeline.svg
git commit -m "docs : D-018 reranking, progress, diagram"
```
