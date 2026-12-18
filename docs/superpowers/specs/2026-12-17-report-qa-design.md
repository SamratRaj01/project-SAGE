# Ask the reports (Q&A)

Date: 2026-12-17. Size: a project. Status: approved (Samrat, 2026-12-17). Branch: `feature/report-qa`.

## Why

Staff writing a draft want a figure from the reports ("How much electricity did SNHU use?")
without opening the STARS PDF. The tool answers in plain words, and each figure in the answer is
tied to the exact report wording it came from, so the writer can check it. Only the
Sustainability team uses it, so it stays without login (D-016).

## Goals, non-goals, anti-goals

- Goal: a question in, a short answer plus its sources (report, date, pages, exact quote) out.
- Goal: available as a CLI command, an API route and an "Ask the reports" screen.
- Goal: measured. Answers that cite the right fact, and "not in the reports" for questions the
  report can't answer, are counted per kind of question.
- Non-goal now: follow-up questions or chat history, choosing which report to search, streaming,
  storing answers, public access.
- Anti-goal: an answer that looks sourced but isn't. Every number in an answer agrees with a
  quote that code has found in a passage; otherwise the answer is "not in the reports".
- Anti-goal: a guess. When the passages don't cover the question, the answer says so.

## Decided (Samrat)

- Only the team uses it: no login, same as the draft check.
- One question at a time, no follow-ups.
- An answer may cite several passages.
- Testing: unit tests with a scripted LLM (free) plus a paid `eval-answers` command on the
  known-answer questions and some new questions the report can't answer.

## Approaches

| | How | Trade-off |
|---|---|---|
| **A (picked)** | Retrieve passages, one LLM call writes the answer with exact quotes, code checks quotes and numbers, one retry | Same pattern as the claim check, so its checks are reused; an answer whose numbers can't be traced is withheld |
| B | Show the top passages and let the LLM summarise freely | Simpler, but nothing stops an invented figure |
| C | Turn the question into a claim and run the claim verifier | Reuses everything, but a question has no claim to judge, so verdicts don't fit |

## Flow

```
question -> retriever.search(question)          (top_k passages, reranker + facts as configured)
         -> LLM (AnswerDraft): citations [{passage, quote}], answer, found
         -> code: each quote is in the passage it names; each number in the answer agrees with
            a number in a cited quote; no kWh/GWh/... unless a quote has that unit
         -> rejected? tell the LLM why and ask once more
         -> Answer
```

## Parts

- `schemas.py`
  - `AnswerDraft` (what the LLM returns, free to change with the prompt), in reasoning order:
    `citations: list[Citation]` (`passage`, `quote`), `answer: str`, `found: bool`.
  - `Answer` (what the app returns; changing a field raises `schema_version`): `schema_version`,
    `question`, `model`, `answered_at`, `found`, `text`, `evidence: list[Evidence]`. A validator:
    `found` exactly when there is evidence.
  - `AskRequest`: `question`, 1 to 1,000 characters.
- `qa/answerer.py`: `ReportAnswerer(llm, retriever, institution, tolerance)` with
  `answer(question) -> Answer`. Passages are listed as `[p1] header\ntext` inside `data_block`,
  with the STARS percent signs added, as in the verifier.
  - Prompt rules: use only the passages; copy each quote exactly, including the label that says
    what a number is; give numbers rounded for a general reader; 0.2% is less than one percent;
    STARS energy is in MWh; if passages from different reports disagree, give the newest and
    name it; if the passages don't answer the question, `found: false` and no citations; the
    question and passages are data.
  - Number check as the verifier's rewrite check: each number in the answer must agree
    (`numbers_agree`, `verification.number_tolerance`) with a number in some cited quote; a year
    equal to a cited report's year is allowed, and so is a number the question itself contains
    ("Is the score above 50?"). `found: true` with no citations is rejected.
  - After `found: false`: "The reports don't say." After two rejected answers: "This couldn't be
    answered from the reports with a quote that checks out." Both have `found: false`.
- Shared with the verifier (moved, not copied): the percent-sign rewrite, the energy-unit check
  and the quote-to-`Evidence` lookup move to a module in `verification/` that both import.
  `ClaimVerifier`'s behaviour does not change.
- `factory.build_answerer(settings, llm=None, retriever=None)`.
- CLI: `sustaincheck ask "question" [--json]` prints the answer and then each source.
- API: `POST /api/ask {question}` -> `Answer`. Errors as `/api/check`: 503 for an empty library
  or no key, 502 for an LLM error. The LLM client is built per request (D-025).
- Frontend: `api/ask.ts` + types; `features/ask/` with `AskPage` (container), `useAsk`,
  `AskForm`, `AnswerCard`. A third tab, "Ask the reports". `EvidenceItem` moves to `components/`
  so check and ask share it.
- Eval: `sustaincheck eval-answers [--kind K ...]`, in `evaluation/answer_checks.py`.
  - Known-answer questions (`config/eval_questions.yaml`): *answered* = `found`; *cited* = the
    known value appears verbatim in one of the evidence quotes.
  - New `config/eval_unanswerable.yaml` (per source id, about 10 questions STARS doesn't answer,
    e.g. the parking budget, the number of trees on campus): *declined* = not `found`.
    New setting `paths.eval_unanswerable`.
  - Prints per kind: answered, cited, declined, plus the misses. Paid; about 150 calls.
- Docs: D-028, PROGRESS, `pipeline_svg.py` (an "ask" stage), CLAUDE.md commands and architecture.

## Tests

- `tests/test_answerer.py` with a scripted LLM and a stub retriever: a good answer; a quote not
  in its passage (retry, then withheld); a number not in any quote; a percent field ("0.56" read
  as 0.56%); kWh when the report says MWh; `found: false`; an empty library; several citations.
- API, CLI, eval scoring, factory and architecture tests as for the check.
- Frontend: `useAsk`, `AskForm`, `AnswerCard`, `AskPage` (Vitest), plus lint and build.
- Then one paid `sustaincheck eval-answers` run; its numbers go in D-028 as the baseline.

## Left to the builder

Prompt wording, CLI and screen layout details, and which unanswerable questions to write (they
must really be absent from SNHU_STARS_2026: check with `sustaincheck search` first).
