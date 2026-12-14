# Claim extraction and claim check

Date: 2026-12-10. Size: a project. Status: approved (Samrat, 2026-12-10). Branch: `feature/extraction`.

| Stage | What | When |
|---|---|---|
| 1 | Claim extraction: draft -> list of claims, measured on its own | first |
| 2 | Claim check: claim + retrieved passages -> verdict, quote, corrected wording | after stage 1 is measured |
| 3 | `POST /api/check` and the "Check a draft" screen | next, its own short design |

## Why

Figures drift when staff copy them from reports into posts and pages: they become outdated, rounded
up, or a goal turns into an achievement. The tool finds each claim in a draft, compares it with the
approved reports, and says what to do about it. It advises; a person decides.

## Goals, non-goals, anti-goals

- Goal: a draft in, one structured JSON result out, with a verdict for every claim found.
- Goal: the JSON can change later without breaking its readers.
- Goal: the LLM provider is a setting.
- Goal: missed claims, wrongly included claims, catch rate and false alarms are measured.
- Non-goal now: the API route, the screen, the facts table, a source-precedence rule, an injection
  classifier, storing results in a database.
- Anti-goal: a verdict that looks verified but isn't. Every "Holds up" has a quote code has found.

## Decided (Samrat)

- The classes are the proposal's three verdicts: Holds up, Needs a fix, No source found.
- A plainly wrong claim ("STARS Gold" when the report says Silver, or a figure that is too low)
  is "Needs a fix".
- "No source found" returns just that: no evidence, no rewrite.
- The corrected wording comes from the retrieved passages.
- The result is a well-structured, serializable JSON that is easy to change.
- "We" / "our" in a draft means SNHU / Southern New Hampshire University. This may change, so it is
  a setting.

## Approaches

| | How | Trade-off |
|---|---|---|
| **A (recommended)** | The LLM lists claims with their exact words; code checks the words are in the draft and reports numbers no claim covers | Handles several claims in one sentence; the LLM can still miss a claim that has no number |
| B | Code splits sentences, the LLM labels each | Looks at every sentence, but mixes two claims in one sentence |
| C | Rules only (numbers, dates, rating words) | Free, but misses achievements with no number |

A matches the proposal (the LLM finds claims, code verifies), and its number check is the useful
part of C.

## Flow

```
draft -> clean (strip hidden characters, enforce length)
      -> LLM: list claims            -> code: each quote is in the draft; find uncovered numbers
      -> per claim: Retriever.search(claim text), top 5
      -> LLM: verdict for one claim  -> code: passage id, quote, numbers, rewrite
      -> CheckResult (JSON)
```

Search always returns its nearest passages, so "No source found" is never an empty result. The LLM
decides that no passage covers the claim, or code rejects its quote.

## Data structure

Two separate sets of Pydantic models in `schemas.py`:

1. **What the app returns**: `CheckResult`. The API and frontend will read only this.
2. **What the LLM returns**: `ExtractedClaims`, `VerdictDraft`. Small, and free to change with the
   prompt. Code maps them to the first set and adds report title, date and pages from the store, so
   the LLM can't invent a source.

```json
{
  "schema_version": "1.0",
  "draft_hash": "9f2c...",
  "model": "...",
  "checked_at": "2026-12-10T17:30:00Z",
  "claims": [
    {
      "id": "c1",
      "text": "More than 90% of SNHU's academic departments offer sustainability courses",
      "quote": "More than 90% of our academic departments offer sustainability courses",
      "start": 0,
      "end": 73,
      "type": "number",
      "result": {
        "verdict": "needs_a_fix",
        "reason": "rounded_up",
        "explanation": "The report gives 82.76%.",
        "evidence": [
          {
            "chunk_id": "SNHU_STARS_2026_chunk_18",
            "source": "SNHU_STARS_2026",
            "report_title": "STARS Report",
            "report_date": "2026-02-26",
            "pages": [19],
            "quote": "Percentage of departments with sustainability course offerings:\n82.75862068965517"
          }
        ],
        "rewrite": "About 83% of our academic departments offer sustainability courses"
      }
    }
  ],
  "not_checked": [{"text": "1,200", "start": 130, "end": 135}]
}
```

(Values are examples.) `start` / `end` index the cleaned draft. `result` is null when only
extraction has run, so stage 1 already produces this structure.

| Field | Values |
|---|---|
| `type` | `number`, `date`, `rating`, `achievement` |
| `verdict` | `holds_up`, `needs_a_fix`, `no_source_found` |
| `reason` (only for `needs_a_fix`) | `outdated`, `rounded_up`, `overstated`, `incorrect` |

Enforced by the models:

| Verdict | evidence | reason | rewrite |
|---|---|---|---|
| `holds_up` | at least one | none | none |
| `needs_a_fix` | at least one | required | required, except after a rejected rewrite (below) |
| `no_source_found` | none | none | none |

Changing it later: a new optional field or list value is an ordinary edit; removing, renaming or
changing the meaning of a field raises `schema_version`. The draft text is never in the result,
only its hash and the quoted claims.

## Checks done by code

- **Draft quote:** must be in the draft, ignoring differences in spacing, quote marks and case.
  Otherwise the claim is dropped; if it had a number, that number appears in `not_checked`.
- **Not checked:** every number written in digits (including years) that no claim covers. A claim
  covers a number only if the number is inside its quote and also in the claim's own text, so a
  quote that spans a whole sentence can't hide a number nobody checked.
  Numbers written as words are not detected.
- **Passage id and quote:** the id must be one of the passages sent, and the quote must be in that
  passage. The report date in the passage header also counts as evidence for a date.
- **Numbers, for `holds_up`:** the LLM pairs each number in the claim with the one in the passage;
  code checks that both exist and that they agree.
- **Rewrite:** rejected if it has a number that isn't in the evidence, by the same comparison.

**When two numbers agree.** STARS prints `82.75862068965517` and `12,886.625` where people write
83% and 12,886, so exact comparison would reject correct claims.

- Percentages are compared as printed and **never multiplied by 100**. STARS prints the renewable
  energy share as `0.2003864`, and that means 0.2%, not 20% (54.61 of 27,252.345 MWh).
- "Billion" etc. is expanded.
- They agree if they differ by at most 1% (`verification.number_tolerance`), or if the report's value,
  rounded or cut to the claim's last printed digit, equals it and is within 10%.
- A year must be exact.
- "Over" and "under" need only be true ("over 90%" for 96.15 is fine); "nearly" must be close and not
  above.
- The LLM sees a % sign after STARS percentage fields, which print none. A claim in kWh is rejected
  unless the quote says kWh, since STARS energy is in MWh.
- "100%" must be exact: 99.5% is not "100% renewable".

**When a check fails:** the LLM gets one retry that says what failed. If it fails again, the verdict
is `no_source_found`, with an explanation that the answer could not be verified. One exception: if
only the rewrite fails, the claim stays `needs_a_fix` with its evidence and no rewrite, because the
problem found is still real.

An API error (bad key, rate limit, network) stops the whole check with a clear message. It is never
reported as "No source found".

## Structure

| Part | Job |
|---|---|
| `interfaces.py`: `LLMClient` | `complete(system, user, schema) -> schema instance` |
| `llm/` | one client per provider; only `factory.py` imports it |
| `claims/` | draft cleaning, extraction prompt, quote check, uncovered numbers |
| `verification/` | verdict prompt, number comparison, quote and rewrite checks |
| `pipelines/check_draft.py` | Pipeline 2: draft -> `CheckResult` |
| `cli.py` | `sustaincheck check FILE [--extract-only] [--json]` |

`SearchResult` gains optional `report_title`, `report_date` and `pages`. The store already holds
them, but search doesn't return them.

New settings: `institution` (`name: Southern New Hampshire University`, `short_name: SNHU`), used in
the prompts to resolve "we" / "our"; `llm` (`provider`, `model`); `verification.number_tolerance`;
`checking` (`max_words: 5000`, `max_claims: 50`). A draft over a limit is refused with a message,
never cut silently. The API key goes in `.env`.

The draft and passages go in the prompt between delimiters, marked as data. The LLM gets no tools.

## Testing and measuring

- Unit tests use a fake `LLMClient`: no key, no network.
- `config/test_drafts.yaml`: 10 short drafts we write from the public STARS report, each listing its
  expected claims and verdicts, with planted errors (rounded up, goal as achievement, wrong rating,
  no source) and some opinions that should be ignored. M4 grows this to 30+.
- `sustaincheck eval-claims` reports, for extraction, missed and wrongly included claims; for the
  check, catch rate and false-alarm rate. It needs a real model.

The model is Gemini Flash-Lite (D-023). Unit tests stay offline.

## Known limits

- One report is loaded and drafts carry no date, so `outdated` can rarely be told apart from
  `incorrect`. The verdict is the same.
- If search misses the right passage, a true claim gets "No source found".
- With two STARS years loaded, the result depends on which year's passage ranks first, until the
  Sustainability team gives the precedence rule.

## Calls made by Claude (correct any)

1. Claims that hold up are never reworded.
2. The 1% tolerance and the rounding rules above. The Sustainability team should confirm them.
3. One retry, then "No source found"; a rejected rewrite leaves "Needs a fix" without one.
4. The limits: 5,000 words (from the proposal) and 50 claims.
5. Only public reports and drafts we write go to an LLM until there is written permission.
