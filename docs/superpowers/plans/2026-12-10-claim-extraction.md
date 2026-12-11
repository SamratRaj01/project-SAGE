# Claim Extraction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** `sustaincheck check draft.txt` lists a draft's claims as structured JSON, using a fake
model that can be swapped for a real one.

**Architecture:** Stage 1 of the spec. `LLMClient` is a protocol and `factory.build_llm` picks the
client. `ClaimExtractor` asks it for claims, and code checks every quote against the draft. The
result is a `CheckResult` whose claims have `result: null` until stage 2.

**Tech Stack:** Python 3.11, pydantic v2, Typer, pytest. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-10-claim-check-design.md`

## Global Constraints

- CLAUDE.md rules: tight comments, settings in `config.py` + `settings.yaml`, types in
  `schemas.py`, only `factory.py` imports concrete clients, no deprecated APIs.
- Tests use no key and no network.
- The fake's output is never presented as real: `model` is `fake-rules` and the CLI warns.
- The draft text is never logged or stored. Limits: 5,000 words, 50 claims; over = refused.
- No commits unless Samrat asks.

## Review Focus

1. A quote `20%` must not match inside `120%` or `1.20%`.
2. Curly quotes, double spaces and line breaks in the draft still match the LLM's quote.
3. A draft that contains the prompt's own closing delimiter can't end the draft block early.
4. A whole-sentence quote must not hide a number the claim leaves out.
5. Setting an unwired provider (`anthropic`) fails with a clear message and doesn't break search.

## Tasks

### Task 1: Result structure
**Files:** `schemas.py`, `tests/test_claim_schemas.py`
**Produces:** `TextSpan`, `Evidence`, `ClaimVerdict`, `Claim`, `CheckResult`, `ExtractedClaim`,
`ExtractedClaims`.
- [x] Tests: JSON round trip; each verdict's rules from the spec's table; unknown type rejected.
- [x] Implement; tests pass.

### Task 2: Draft cleaning and quote matching
**Files:** `claims/draft.py`, `tests/test_draft.py`
**Produces:** `DraftError(ValueError)`, `clean_draft(text, max_words) -> str`,
`find_quote(draft, quote, start=0) -> tuple[int, int] | None`, `find_numbers(text) -> list[TextSpan]`,
`uncovered_numbers(draft, claims) -> list[TextSpan]`.
- [x] Tests: hidden characters removed, empty and over-long drafts refused, Review Focus 1, 2, 4.
- [x] Implement; tests pass.

### Task 3: LLM interface, fake model, extractor
**Files:** `interfaces.py`, `llm/fake.py`, `claims/extractor.py`, `config.py`, `settings.yaml`,
`.env.example`, `factory.py`, `tests/test_extractor.py`, `tests/test_architecture.py`
**Produces:** `LLMClient` (`model`, `complete(*, system, user, schema)`), `RuleBasedFakeLLM`,
`ClaimExtractor(llm, institution, max_claims).extract(draft) -> list[Claim]`, `build_llm(settings)`,
`build_extractor(settings)`.
- [x] Tests: invented quotes dropped, duplicates dropped, ids in draft order, too many claims
  refused, institution name in the prompt, Review Focus 3 and 5.
- [x] Implement; tests pass.

### Task 4: Pipeline, CLI, test drafts, eval
**Files:** `pipelines/check_draft.py`, `evaluation/claim_checks.py`, `cli.py`,
`config/test_drafts.yaml`, `tests/test_check_draft.py`, `tests/test_claim_checks.py`
**Produces:** `check_draft(text, extractor, max_words) -> CheckResult`; `sustaincheck check FILE
[--json]`; `sustaincheck eval-claims`.
- [x] Tests: end-to-end result, missed and wrongly included counts, every expected quote in
  `test_drafts.yaml` is in its draft, CLI JSON is valid and errors are one line.
- [x] Implement; `make lint test` passes; run both commands on the 10 drafts.

### Task 5: Docs
- [x] `DECISIONS.md` D-022, `PROGRESS.md`, `CLAUDE.md`, `pipeline_svg.py` rerun.
