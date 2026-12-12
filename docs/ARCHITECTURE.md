# Architecture

Status: foundation **implemented in Phase 1** (config, logging, errors, DB + migrations, sessions,
health, frontend shell + proxy). Everything else is design. Update when implementation diverges.

### Implemented AI provider notes (Phase 3)
- `app/ai/` is the only code that talks to Gemini. Pipeline code depends on the `LLMProvider`
  protocol (`app/ai/provider.py`); tests inject a labelled fake client (`tests/doubles/`).
- `app/prompts/` holds versioned prompt files + registry; `app/services/ai_telemetry.py` writes
  `ai_calls` rows from the provider's recorder callback (via `asyncio.to_thread`).
- The provider is built once in `create_app` (`app.state.ai_provider`, None without a key) and used
  only by background jobs, never by request handlers directly.

### Implemented analysis notes (Phase 4)
- `app/analytics/` pure functions → `ChatAnalytics`, cached in `analytics` by version.
- `app/jobs/runner.py` `JobRunner`: persistent `jobs` rows, one job at a time in the server's event
  loop, woken on enqueue, polls every 5 s as a fallback; on start, `running`/`queued` rows left by
  a crash are marked failed ("interrupted") so nothing silently resumes or pretends to finish.
- `app/pipeline/` stage implementations (stage 1 so far); `app/services/artifacts.py` cache.
- Frontend chat routes share a layout (`ChatShell`) with five tabs: Overview (includes the
  statistics), Group story (`/story`: conversation map, group, Wrapped and lore behind a section
  switcher; the section is the URL hash), People, Universe, Ask AI. The pre-2026-12-12 routes
  `/stats`, `/map`, `/group`, `/wrapped`, `/lore` redirect in `next.config.ts`. Charts are small hand-built HTML/CSS
  components in `src/components/charts/` (thin columns, hairline grid, tooltip, table view).

### Implemented parsing + upload notes (Phase 2)
- `app/parsing/` is pure (no I/O): `decoding` → `parser` (uses `patterns`, `dates`) → `ParsedChat`
  dataclasses. Persistence in `app/services/chats.py`; routes in `app/api/routes/chats.py`.
- Upload is a raw request body, read in the async route with a byte cap; parse + insert run in a
  worker thread (`run_in_threadpool`). 485k messages ≈ 12 s end to end locally.
- `next.config.ts` sets `experimental.proxyClientMaxBodySize: "64mb"`: the `/api` rewrite buffers
  bodies (default 10 MB) and larger uploads otherwise stall until a 30 s timeout.
- Retention: `app/services/retention.py` sweeper task started in the app lifespan.

### Implemented foundation notes (Phase 1)
- `app/main.py:create_app(settings)` factory; run with `uvicorn app.main:create_app --factory`.
- Settings: `app/core/config.py` (pydantic-settings, `backend/.env`). Production refuses to start
  without `GEMINI_API_KEY` or with insecure cookies; errors name variables, never values.
- Logging: JSON lines to stdout; request ID captured when each record is created. Pure-ASGI
  `RequestContextMiddleware` sets `X-Request-ID`, logs method/path/status/duration only, and turns
  unexpected exceptions into a safe 500 JSON body that keeps the request ID.
- Errors: `{"error": {category, message, request_id, details?}}`; validation errors never echo
  input values.
- DB: SQLAlchemy 2 sync sessions (FastAPI threadpool), SQLite pragmas WAL/foreign_keys/busy_timeout,
  data dir created with 0700. Alembic runs on startup when `AUTO_MIGRATE=true`.
- Frontend: Next.js 16.5 (App Router, `cacheComponents`), Tailwind v4 tokens in
  `src/app/globals.css`. Theme (owner's choice, 2026-12-12, replacing earlier anime and pirate looks): the
  clean style of messaging and photo-sharing apps, with no platform's logo, icons or exact brand
  colours. Always dark (owner's choice, 2026-12-12; `color-scheme: dark`, print stays light): near-black
  background with soft colour glows, a faint doodle pattern of chat icons
  and a few floating reaction emojis (`components/social-backdrop.tsx`; reactions off under
  reduced motion); dark rounded cards (`.anime-panel`, name kept). Results are chat bubbles:
  `.bubble--in` (left, with tail) for AI findings, `.bubble--out` (green, right) for the user's own
  Ask AI question, `.bubble--quote` for quoted chat messages. Every select/textarea/text input in
  `main` is a rounded composer bar (unlayered rule in globals.css); Ask AI has a round send button
  and Return sends (Shift+Return = new line), pill buttons (`.btn-3d`,
  `.btn-cta` pink→violet gradient), pill `.badge`s, `.plaque` tabs as filter chips (current = ink),
  `.story-ring` gradient avatar rings, `.bubble--in/--out` chat bubbles, `.text-story` gradient
  words, `.title-card` bold ink headings (all in `@layer components` so utilities still win). The
  chat page header is profile-style (avatar with initials in a story ring, counts). Text always sits
  on a solid surface; the e2e axe scan enforces AA contrast. Fonts: Plus Jakarta Sans (display),
  Geist (body and `font-mono` labels, semibold with tabular digits). `next.config.ts` rewrites `/api/*` → `BACKEND_URL`.

## 1. Shape of the system

A two-app monorepo, one backend process, one database file (locally). No microservices.

```
┌──────────────────────────┐   HTTPS/JSON    ┌─────────────────────────────────────────────┐
│ frontend/ (Next.js 16,   │ ──────────────► │ backend/ (FastAPI)                           │
│ React, TS, Tailwind)     │ ◄────────────── │  api/        routes, request/response models │
│  - upload + consent      │   session cookie│  parsing/    WhatsApp parser (pure Python)    │
│  - reports, universe,    │                 │  analytics/  deterministic statistics         │
│    wrapped, lore, ask    │                 │  ai/         provider interface + Gemini      │
│  - polls job progress    │                 │  prompts/    versioned prompt files           │
└──────────────────────────┘                 │  pipeline/   6-stage analysis orchestration   │
                                             │  retrieval/  FTS5 (+ embeddings) evidence    │
                                             │  jobs/       persistent in-process job runner │
                                             │  imaging/    image generation (optional)      │
                                             │  db/         SQLAlchemy models, repositories  │
                                             │  schemas/    Pydantic domain + AI schemas     │
                                             └───────────────┬─────────────────────────────┘
                                                             │
                                      ┌──────────────────────┼─────────────────────┐
                                      ▼                      ▼                     ▼
                               SQLite (WAL, FTS5)     data/images/ (local)   Google Gemini API
                               → Postgres later       → object store later
```

The browser never talks to Gemini. The Next.js app calls the FastAPI backend (proxied through
Next.js rewrites in development so cookies stay same-origin).

## 2. Technology decisions

| Concern | Decision | Why |
|---|---|---|
| Backend | Python 3.15 (installed), FastAPI, Pydantic v2, Uvicorn | Required stack; wheels for pydantic-core and SQLAlchemy exist for cp315 arm64 (checked in Phase 0). |
| Python env | `venv` + `pip` with `pyproject.toml` and pinned versions | `uv`/`poetry` not installed; avoids an extra tool. |
| AI SDK | `google-genai` (official Google Gen AI SDK) | Required. Structured output via `response_schema` + Pydantic validation. |
| Database | SQLite via SQLAlchemy 2.x + Alembic migrations, WAL mode | Zero-install locally, adequate for one-node deployment. SQLAlchemy keeps a Postgres migration path (only FTS needs a swap). |
| Background jobs | Persistent job table + in-process asyncio worker | No Redis/Docker available, single process is enough. Progress is written by real pipeline steps; jobs interrupted by a restart are marked failed-retryable, never silently "completed". Up to `JOB_CONCURRENCY` (default 3) jobs run at once; jobs of one chat that read each other's results take turns (one per chat and kind; profile and roast jobs share a lane). Swappable for a queue later. |
| Retrieval (Ask AI, evidence) | SQLite FTS5 (BM25), implemented in Phase 10 | FTS5 is built into SQLite; no vector DB needed initially. Add embeddings only if measured retrieval quality requires them. |
| Image storage | Local `data/images/` (gitignored), served via authenticated endpoint | Abstracted behind a storage interface for a bucket later. |
| Frontend | Next.js 16 (App Router), React, TypeScript strict, Tailwind CSS | Required stack; latest stable on npm at Phase 0 is 16.5.1. |
| Charts | Hand-built HTML/CSS components (decided Phase 4) | No chart library needed for columns/bars; each chart has a table view. |
| Testing | pytest (+ httpx test client), Ruff, mypy; Vitest + Testing Library, ESLint, `tsc`; Playwright for E2E in Phase 11/12 | Standard, maintained. |

## 3. Key internal concepts

- **Chat** — one uploaded export, owned by one browser session. Raw upload is parsed in memory and
  **not retained**; only normalised messages are stored.
- **Participant** — stable ID `p_<n>` per chat (ordered by first appearance) plus a DB UUID. Display
  names are attributes, never keys. Name collisions/renames are handled by the parser.
- **Message** — stable ID `m_<ordinal>` per chat (zero-padded in storage, compact in prompts),
  with timestamp (naive local time as exported + parse confidence), sender participant ID or
  `null` for system, type (`text`, `media_omitted`, `deleted`, `system`, `poll`, `location`,
  `contact`, `edited`, ...), original text untouched.
- **Analysis artifact** — any AI output (intelligence, observations, profile, roast set, universe,
  storyline, wrapped narrative, lore) stored as validated JSON with cache key:
  `(chat_id, kind, subject_id, prompt_version, schema_version, model_id, config_hash)`.
- **Job** — a background unit of work with status, progress (steps done / total, current step
  label), error category, and the artifact IDs it produced.

## 4. Request flow (upload → report)

1. `POST /api/chats` (multipart, consent flag required) → validate size/extension/encoding/content
   sniff → parse → store chat, participants, messages → compute deterministic analytics →
   return chat summary (participants, type, date range, counts). No AI involved.
2. User picks a person/group/universe → `POST /api/chats/{id}/analyses/...` creates a job (or
   returns the cached artifact) → worker runs only the pipeline stages that are missing.
3. Frontend polls `GET /api/jobs/{id}` for real progress, then fetches the artifact.
4. Python validators check every cited message ID and every number before an artifact is saved;
   QA flags are stored alongside and drive what the UI shows.

## 5. Scaling notes

- Large chats: chunking keeps each Gemini call bounded; stages run per chunk then merge.
- Parser streams line by line; target: 100k+ messages without loading derived structures twice.
- Concurrency limited by a semaphore around Gemini calls (rate limits), configurable.
- Moving to Postgres + a real queue + object storage is a deployment-phase decision, not needed for
  correctness.

## 6. Repository layout (target)

```
backend/   app/{api,core,parsing,analytics,ai,prompts,pipeline,retrieval,jobs,imaging,db,schemas}
           tests/{unit,integration,fixtures}   pyproject.toml   alembic/
frontend/  src/{app,components,lib,styles}    tests/
docs/      architecture, schema, API, pipeline, security, testing, external dependencies
data/      runtime only (db, images) — gitignored
```
