# Frontend Search Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A separate React frontend for searching the report library, started together with the
backend by one command.

**Architecture:** `frontend/` is a Vite + React + TypeScript app that only talks to FastAPI over
HTTP at `/api`. Inside it: an API service layer (`src/api/`), custom hooks for data/state, and
container + presentational components grouped by feature. In dev, Vite proxies `/api` to
uvicorn; `make dev` starts both.

**Tech Stack:** Vite, React 19, TypeScript, CSS modules, Vitest + React Testing Library + jsdom,
ESLint (Vite template); FastAPI `APIRouter` on the backend.

**Spec:** `docs/superpowers/specs/2026-12-03-frontend-design.md`

## Global Constraints

- No authentication anywhere.
- No Redux, no TanStack Query, no component library. State via `useState` inside hooks.
- Components never call `fetch`; only `src/api/client.ts` does.
- FastAPI stays API-only: no static-file serving, no CORS middleware.
- Endpoints: `GET /api/health`, `POST /api/search`; `/docs` unchanged.
- Passages render as text (React escaping), never `dangerouslySetInnerHTML`.
- Repo rules (CLAUDE.md): tight comments, no deprecated APIs, `make lint test` green, Python line
  length 100. Commit only when Samrat asks.

## Review Focus

1. Backend not running, or still loading the model: the Vite proxy answers 500/502 with a
   non-JSON body, or `fetch` throws. Expect a readable "Can't reach the SustainCheck API" message,
   not a crash or `Unexpected token`. (Task 2)
2. Whitespace-only query: backend returns 422. Expect the submit button disabled, so no request.
   (Task 4)
3. Two searches in quick succession where the first answers last: expect the second query's
   results to stay on screen. (Task 3)
4. Empty library (`chunks: 0`): expect a hint to run `sustaincheck ingest` instead of a silent
   empty filter. (Task 5)
5. Passage with HTML-looking text or line breaks: shown literally, line breaks kept. (Task 4)

---

### Task 1: Backend routes under `/api`

**Files:**
- Modify: `src/sustaincheck/api/app.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Produces: `GET /api/health -> HealthResponse`, `POST /api/search (SearchRequest) -> list[SearchResult]`.

- [ ] **Step 1:** In `tests/test_api.py`, change every `/health` and `/search` URL to
  `/api/health` and `/api/search`, and add:

```python
def test_old_paths_are_gone(client):
    assert client.post("/search", json={"query": "x"}).status_code == 404
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_api.py -q`. Expected: FAIL (404s on
  the new paths).
- [ ] **Step 3:** In `create_app`, move both handlers onto `APIRouter(prefix="/api")` and
  `app.include_router(router)`.
- [ ] **Step 4:** Run `make lint test`. Expected: all pass.

### Task 2: Frontend scaffold + API service layer

**Files:**
- Create: `frontend/` from `npm create vite@latest frontend -- --template react-ts`; strip the demo
  content (counter, logos, `App.css`, `assets/`).
- Modify: `frontend/vite.config.ts` (proxy + Vitest), `frontend/package.json` (`"test": "vitest run"`),
  `.gitignore` (`frontend/node_modules`, `frontend/dist`)
- Create: `frontend/src/test/setup.ts` (imports `@testing-library/jest-dom/vitest`)
- Create: `frontend/src/api/types.ts`, `frontend/src/api/client.ts`, `frontend/src/api/search.ts`
- Test: `frontend/src/api/client.test.ts`, `frontend/src/api/search.test.ts`

**Interfaces:**
- Produces (`types.ts`): `SearchResult {id, text, source, chunk_index, score}`,
  `SearchRequest {query: string; k?: number; source?: string}`,
  `HealthResponse {status, chunks, sources: string[]}` — field names exactly as `schemas.py`.
- Produces (`client.ts`): `class ApiError extends Error { status: number }`,
  `apiGet<T>(path: string): Promise<T>`, `apiPost<T>(path: string, body: unknown): Promise<T>`.
  Paths are relative to `/api` (`apiGet("/health")`).
- Produces (`search.ts`): `search(req: SearchRequest): Promise<SearchResult[]>`,
  `getHealth(): Promise<HealthResponse>`.

- [ ] **Step 1:** Scaffold, `npm install`, then
  `npm install -D vitest jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event`.
  Vite config: `server.proxy["/api"]` → `process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000"`;
  `test: { environment: "jsdom", setupFiles: "./src/test/setup.ts" }`.
- [ ] **Step 2:** Write `client.test.ts` with `vi.stubGlobal("fetch", ...)`:
  - `apiGet` resolves parsed JSON on 200 and calls `fetch("/api/health", ...)`.
  - 422 with `{"detail": "query is empty"}` → `ApiError` with `status 422`, message `"query is empty"`.
  - 422 with FastAPI list detail `[{"msg": "String should have at least 1 character"}]` → message
    is that `msg`.
  - 502 with body `"Bad Gateway"` (not JSON) → `ApiError` status 502, message
    `"Can't reach the SustainCheck API"`.
  - `fetch` rejects (`TypeError`) → `ApiError` status 0, same message.
- [ ] **Step 3:** Write `search.test.ts`: `search({query: "q", k: 3})` POSTs JSON
  `{"query":"q","k":3}` to `/api/search` with `content-type: application/json`; `getHealth()`
  GETs `/api/health`.
- [ ] **Step 4:** `npm test` → FAIL. Implement the three files. Status ≥500 or 0 always maps to the
  "Can't reach" message; otherwise use `detail` (string, or first list item's `msg`), falling back
  to `"Request failed (<status>)"`.
- [ ] **Step 5:** `npm test`, `npm run lint`, `npm run build` → all pass.

### Task 3: Hooks

**Files:**
- Create: `frontend/src/features/search/useSearch.ts`, `useLibraryInfo.ts`
- Test: `useSearch.test.ts`, `useLibraryInfo.test.ts` (same folder; mock `../../api/search`)

**Interfaces:**
- Consumes: `search`, `getHealth`, `ApiError` from Task 2.
- Produces: `useSearch(): { results: SearchResult[]; loading: boolean; error: string | null;
  searched: boolean; run(req: SearchRequest): void }` and
  `useLibraryInfo(): { info: HealthResponse | null; error: string | null }`.

- [ ] **Step 1:** Tests (`renderHook`, `waitFor`):
  - `run` sets `loading` true, then `results` from the mock, `searched` true, `error` null.
  - a rejected `ApiError("boom")` → `error === "boom"`, `results` emptied.
  - stale response: first `run` resolves after the second → final `results` are the second's.
  - `useLibraryInfo` returns `info` from `getHealth`, or `error` on rejection.
- [ ] **Step 2:** `npm test` → FAIL. Implement; stale responses dropped with a request counter in
  a `useRef`.
- [ ] **Step 3:** `npm test` → pass.

### Task 4: Presentational components

**Files:**
- Create in `frontend/src/components/`: `Spinner.tsx`, `ErrorMessage.tsx`, `EmptyState.tsx`
  (+ `.module.css` where styled)
- Create in `frontend/src/features/search/`: `SearchForm.tsx`, `ResultList.tsx`, `ResultCard.tsx`,
  `formatSource.ts` (+ `.module.css`)
- Test: `SearchForm.test.tsx`, `ResultList.test.tsx`, `ResultCard.test.tsx`

**Interfaces:**
- `SearchForm({ sources: string[]; busy: boolean; onSearch(req: SearchRequest): void })` —
  fields: query (text), k select `[3, 5, 10, 20]` default `5`, report select ("All reports" =
  no `source`). Trims the query.
- `ResultList({ results: SearchResult[] })`, `ResultCard({ result: SearchResult })`.
- `formatSource(id: string): string` — underscores → spaces (`SNHU_STARS_2026` → `SNHU STARS 2026`).
- `ErrorMessage({ message: string })` (`role="alert"`), `EmptyState({ children })`, `Spinner()`
  (`role="status"`, label "Searching").

- [ ] **Step 1:** Tests:
  - SearchForm: submit disabled for `""` and `"   "`; typing `"  rating "`, choosing k 3 and
    report `SNHU_STARS_2026`, submitting → `onSearch({query: "rating", k: 3, source: "SNHU_STARS_2026"})`;
    with "All reports" → no `source` key; disabled while `busy`.
  - ResultCard: shows `SNHU STARS 2026`, score as `0.87` for `0.8712`; text `"<b>x</b>"` appears
    literally; text over 600 chars shows a "Show more" button that expands to the full text.
  - ResultList renders one card per result, in order.
- [ ] **Step 2:** `npm test` → FAIL. Implement; passage uses `white-space: pre-wrap`.
- [ ] **Step 3:** `npm test`, `npm run lint` → pass.

### Task 5: SearchPage container + App shell

**Files:**
- Create: `frontend/src/features/search/SearchPage.tsx` (+ `.module.css`)
- Modify: `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/index.css`,
  `frontend/index.html` (title "SustainCheck")
- Test: `frontend/src/features/search/SearchPage.test.tsx` (mock `../../api/search`)

**Interfaces:**
- Consumes: hooks from Task 3, components from Task 4.
- Produces: `SearchPage()`; `App()` renders header "SustainCheck" + `SearchPage`.

- [ ] **Step 1:** Tests:
  - status line shows `"372 passages from 1 report"` for health `{chunks: 372, sources: ["X"]}`.
  - `chunks: 0` → text containing `sustaincheck ingest`.
  - submit a query → result cards appear; mock rejection → alert with the message.
  - searched with zero results → "No matching passages".
- [ ] **Step 2:** `npm test` → FAIL. Implement.
- [ ] **Step 3:** `npm test`, `npm run lint`, `npm run build` → pass.

### Task 6: One-command dev start

**Files:**
- Create: `scripts/dev.sh` (executable)
- Modify: `Makefile` (`dev`, `web-test` targets; add to `.PHONY`)

- [ ] **Step 1:** `dev.sh`: `set -euo pipefail`; cd to repo root; `npm --prefix frontend install`
  if `frontend/node_modules` is missing; start `.venv/bin/python -m sustaincheck serve` in the
  background; `trap` on EXIT/INT/TERM kills child processes; poll
  `http://127.0.0.1:${API_PORT:-8000}/api/health` (up to 180 s, exit with a message if the
  backend dies); then `npm --prefix frontend run dev` in the foreground. Pass `API_PORT` through to
  serve (`--port`) and Vite (`VITE_API_TARGET`).
- [ ] **Step 2:** `make dev`, open `http://localhost:5173`, search "What STARS rating did SNHU
  receive?" → results from SNHU_STARS_2026. Ctrl+C → `lsof -i :8000 -i :5173` shows nothing.
- [ ] **Step 3:** `make web-test` runs `npm --prefix frontend test`.

### Task 7: Docs

**Files:** `docs/DECISIONS.md` (D-015 frontend + hosting shape, D-016 no authentication,
superseding the plan's "login required"), `docs/PROJECT_PLAN.md` (security line points to D-016),
`docs/pipeline_svg.py` + rerun (Web UI box built: "Web UI · React · search page", arrow to
`/api`, chips renamed `/api/...`; Check screen still planned), `README.md` (dev section, curl path,
layout), `CLAUDE.md` (commands, architecture, frontend rules), `docs/PROGRESS.md` (log entry),
spec status → approved.

- [ ] **Step 1:** Write the docs; `python docs/pipeline_svg.py`.
- [ ] **Step 2:** Final check: `make lint test`, `make web-test`, `npm --prefix frontend run lint`,
  `npm --prefix frontend run build`.
