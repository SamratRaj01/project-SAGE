# Frontend: search page (design)

2026-12-03 · status: approved (Samrat, 2026-12-03); built per plans/2026-12-03-frontend-search.md

## Intent

A web page for querying the report library and reading the results. It is the first piece of
the client-facing UI: the M3 "Check a draft" screen will be added to the same app once `/check`
exists. Clients (the SNHU Sustainability team) will use it eventually, so it lives in its own
folder as its own app, not as pages inside the Python package.

## Goals

- Separate `frontend/` app that talks to the backend only over HTTP.
- One command starts everything for development.
- Search page: query box, result count (k), report filter, results list.
- Component-based React with a clear structure, so the "Check a draft" screen slots in beside
  search without reshuffling.
- In production, frontend and backend run in separate containers behind one domain.

## Non-goals

- Authentication. Not needed (Samrat, 2026-12-03). Supersedes "login required" in the plan.
- The "Check a draft" screen (needs `/check`, which needs Pipeline 2).
- Rate limits; Dockerfiles and compose (separate follow-up, see Hosting).
- A component library, global state library (Redux etc.) or data-fetching library.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Plain HTML/JS in `src/sustaincheck/web/`, served by FastAPI | Smallest change, no Node; gets tedious as the UI grows |
| **B** | **Separate `frontend/` app (Vite + React + TS)** | **Picked.** Clean split for a client-facing UI that will grow; costs a Node toolchain and a build step |
| C | Gradio / Streamlit | Fastest, but generic look, little control over results and verdicts display |

Picked B (Samrat): a frontend for clients is needed sooner or later, so build it as a separate
app now, plus a script that starts everything in one go.

Hosting shapes considered: FastAPI serving the built files (one container, couples deploys);
**web server serves the frontend and proxies `/api`, separate containers (picked, Samrat)**;
frontend on a separate static host/CDN (needs CORS, not needed for one campus team).

## Frontend structure and patterns

Three patterns, chosen because they mirror how the Python side is already split (one concern per
module, modules talk through typed shapes):

1. **API service layer.** `api/` is the only code that knows URLs and does `fetch`. Components
   never call `fetch`. Types in `api/types.ts` mirror `schemas.py`. Same role as `schemas.py` +
   `factory.py` on the backend: one place to change when the API changes.
2. **Custom hooks for data and state.** `useSearch` and `useLibraryInfo` wrap the API calls and
   own loading / error / data state. Components get plain values from them.
3. **Container and presentational components, grouped by feature.** One container per page
   (`SearchPage`) wires hooks to components. Presentational components (`SearchForm`,
   `ResultList`, `ResultCard`) take props and render, nothing else, so they are easy to test and
   reuse (`ResultCard` becomes the evidence card on the Check screen).

```
frontend/
  src/
    api/
      client.ts          base URL `/api`, fetch + JSON + error mapping
      types.ts           SearchResult, SearchRequest, HealthResponse
      search.ts          search(), getHealth()
    features/
      search/
        SearchPage.tsx   container: uses hooks, passes props down
        SearchForm.tsx   query, k, report filter
        ResultList.tsx
        ResultCard.tsx   report name, passage (collapsed when long), score
        useSearch.ts
        useLibraryInfo.ts
      check/             (later) Check a draft screen
    components/          shared presentational: Spinner, ErrorMessage, EmptyState
    App.tsx              page shell; one page for now, a router when Check arrives
    main.tsx
scripts/dev.sh           starts backend + frontend together, Ctrl+C stops both
```

State stays local (`useState` inside hooks); no global store until two screens need to share
state. Plain CSS modules for styling.

## Backend changes

- **API under `/api`.** `/search` and `/health` move to `/api/search` and `/api/health`, so the
  frontend owns `/`. `/docs` stays. Tests updated.
- No static-file serving and no CORS: FastAPI stays API-only.

## Dev workflow

`make dev` runs `scripts/dev.sh`: installs npm deps if `node_modules` is missing, starts
`sustaincheck serve` (port 8000) and `npm run dev` (Vite, port 5173), and stops both on Ctrl+C.
Vite proxies `/api` to the backend. `npm run build` writes `frontend/dist` (static files).

## Hosting (later; not built in this change)

Docker Compose on one VM, two containers:

```
browser --HTTPS--> web container: Caddy (443, TLS)
                     ├─ /        frontend/dist (baked into this image)
                     └─ /api/*   --proxy--> api container: FastAPI :8000
                                              └─ volumes: data/vector_db, HF model cache
```

- `web`: Node build stage produces `frontend/dist`, copied into a Caddy image.
  `api`: Python image running `sustaincheck serve`. Each redeploys on its own.
- Same origin, so no CORS. No login (see Non-goals); anyone with the URL can use it.
- Vector DB and model cache on volumes, so restarts don't re-download or re-ingest.
- Secrets in `.env` on the server.
- Open: which VM provider SNHU approves.

## Housekeeping

`.gitignore` gets `frontend/node_modules` and `frontend/dist`; D-015 (frontend + hosting shape)
and D-016 (no authentication, superseding the plan) in DECISIONS.md; frontend added to
`docs/pipeline.svg`; README and CLAUDE.md commands and architecture updated; PROGRESS.md entry.

## Checks

- `make lint test` (Python, including the `/api` prefix).
- Frontend: ESLint, `tsc` via `npm run build`, and Vitest + React Testing Library for the API
  client, the hooks and the presentational components (mocked `fetch`, no backend needed).
- Manual run of `make dev` against the real library.

## Left to the builder

Styling details, exact props, how `dev.sh` waits for the backend's model to load.
