# Progress

Newest first. Update at the end of each work session: what was done, what's next, blockers.

## Milestones

| Milestone | Due | Status |
|---|---|---|
| M1 Planning and setup | Nov 22 | Done: proposals sent, repo set up |
| M2 Development: library + claim detection + retrieval | Nov 29 | **In progress.** Retrieval done; claim detection not started; no test drafts yet |
| M3 Working prototype: verdicts + "Check a draft" screen | Dec 6 | Not started |
| M4 Testing: 30+ labelled drafts, catch rate / false alarms | Dec 12 | Not started |
| M5 Handover | Dec 14 | Not started |

## Next up

- [ ] Claim extraction (`claims/`) behind an `llm/` provider interface
- [ ] First 10 test drafts with known errors (need samples from the Sustainability team)
- [ ] Pipeline 2 skeleton: draft -> claims -> evidence (`pipelines/check_draft.py`)
- [ ] `POST /check` in `api/` once Pipeline 2 works, then the "Check a draft" screen (M3)

## Blockers / waiting on

- Sustainability team: approved source list + precedence rule, internal reports, sample past drafts,
  written permission for the LLM API
- Confirm which STARS report is current: the proposals cite Jan 2025, but `data/` has Feb 2026
- LLM API credits / key

## Log

### 2026-12-02
- One venv setup for everyone (D-011): `make setup` creates `.venv`, or, if the repo path
  contains `:`, a venv in `~/.venvs/sustaincheck` with `.venv` linked to it. Dropped
  `Makefile.local` and the VS Code interpreter override.
- The repo folder is now `Applied AI-ML` (no `:`), so this machine uses a plain `.venv` in the
  repo. Rebuilt it; lint clean, 19 tests pass, eval unchanged (168 chunks, top-1 80% / top-3 95%,
  gap 0.383).
- FastAPI skeleton (D-012): `sustaincheck serve` / `make serve`, `GET /health`, `POST /search`.
  The model loads once at startup; searches against the real library take ~40-130 ms. 25 tests
  pass (6 new API tests on the fake embedder).

### 2026-12-01
- Turned the MVP notebook into the `sustaincheck` package: parse -> chunk -> embed -> store ->
  retrieve, plus the `sustaincheck` CLI (`ingest`, `search`, `eval`, `config`).
- Config: `config/settings.yaml` (shared) + `.env` (local), loaded via pydantic-settings.
- 19 unit tests (fake embedder, no model download); ruff lint.
- Ingested SNHU_STARS_2026: 168 chunks. Eval: self-retrieval top-1 80% / top-3 95%, relevance gap
  0.38. Matches the notebook.
- Added CLAUDE.md, docs/PROJECT_PLAN.md, this file and DECISIONS.md. These came after the first
  commit ("initial setup") and aren't committed yet.
