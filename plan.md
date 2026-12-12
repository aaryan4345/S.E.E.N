# plan.md — Phased Development Plan

Statuses: NOT STARTED / IN PROGRESS / COMPLETED / BLOCKED. One phase at a time; stop after each
phase for owner review. External dependencies: `docs/EXTERNAL_DEPENDENCIES.md`.

Roadmap follows the owner's proposed order. Change from the proposal: a thin frontend slice is
built in Phases 1, 2, 4–10 alongside each backend feature (owner explicitly asked for incremental
frontend); Phase 11 polishes and completes it.

---

## Phase 0 — Repository inspection and architecture — COMPLETED (2026-12-12)
- **Objective:** understand repo/environment, choose architecture, create persistent docs.
- **Deliverables:** `AGENTS.md`, `CLAUDE.md`, `goal.md`, `memory.md`, `plan.md`, `CHANGELOG.md`,
  `README.md`, `docs/{ARCHITECTURE,AI_PIPELINE,SECURITY_AND_PRIVACY,DATABASE_SCHEMA,API_SPECIFICATION,TESTING,EXTERNAL_DEPENDENCIES}.md`.
- **Acceptance:** docs accurate and consistent; no application code; environment facts verified.

## Phase 1 — Project foundation — COMPLETED (2026-12-12)
- **Objective:** runnable, testable skeleton of both apps.
- **Tasks:**
  1. `backend/`: `pyproject.toml` (pinned deps), venv, `app/main.py`, settings via
     `pydantic-settings` with startup validation (missing optional `GEMINI_API_KEY` → AI disabled
     flag, not a crash), structured logging with request IDs and no-content policy, error
     handler returning safe JSON errors.
  2. SQLAlchemy engine (SQLite WAL, FKs on), Alembic init, first migration (`sessions` table),
     FTS5 availability check.
  3. Anonymous session middleware (cookie, hashed token).
  4. `GET /api/health` (DB check, `ai_configured`).
  5. `frontend/`: Next.js + TS strict + Tailwind + ESLint; design tokens (type scale, palette,
     spacing); base layout; dev proxy to backend; home page shell showing real backend health.
  6. Tooling: Ruff, mypy, pytest (+httpx), Vitest; `Makefile` or npm scripts for common commands.
  7. `.env.example` files; extend `.gitignore` (Python, venv, `data/`, `private_samples/`, `*.db`).
- **Dependencies:** none external.
- **Acceptance:** `pytest` green (health, settings validation, session cookie); Ruff + mypy clean;
  `npm run lint`, `tsc --noEmit`, `npm run build` succeed; frontend displays real health status
  from backend in the browser; README commands verified.
- **Result:** all met. Backend 15 tests, frontend 3 tests; browser-verified (light/dark/mobile,
  backend-down → Retry → recovered). Deviation: no Makefile (per-app commands documented instead).

## Phase 2 — WhatsApp parser + upload — COMPLETED (2026-12-12; real export verified)
- **Tasks:** format detection (Android `dd/mm/yy, hh:mm - Name: msg`, iOS `[dd/mm/yy, hh:mm:ss] Name: msg`,
  12h/24h, AM/PM variants incl. `a.m.`, narrow NBSP U+202F, LRM marks, 2/4-digit years, `.`/`-`/`/`
  separators); DMY vs MDY disambiguation across the whole file; multiline continuation; system
  events (joins, leaves, encryption notice, subject/icon changes, admin changes, "You deleted this
  message"); attachment placeholders (`<Media omitted>`, `image omitted`, `<attached: ...>`);
  deleted/edited markers; names with colons/emojis/phone numbers; BOM/UTF-16; stable IDs;
  group vs DM detection; parse warnings. Upload endpoint with consent, size/type/content validation,
  storage, delete chat / delete all. Frontend: consent + upload + participants screen.
- **Acceptance:** parser fixture suite (≥ 15 synthetic fixtures incl. Hindi/Hinglish/emoji) green;
  100k-message synthetic file parses within a documented time bound; API tests for upload, isolation
  and deletion pass; manual browser upload of a real export (owner-provided, kept in
  `private_samples/`) shows correct participants.
- **Result:** 20 synthetic fixtures + generated cases (BOM, UTF-16, CRLF, zip, binary, 100k
  messages in ~0.8 s). 66 backend tests, 11 frontend tests green. Browser-verified upload →
  participants → messages → delete / delete-all; 30 MB (291k msgs, ~7 s) and ~50 MB (485k msgs,
  ~12 s) uploads through the Next.js proxy. Real owner export (iPhone group, 271 messages,
  24 people) parsed and uploaded end to end with 0 warnings after two fixes (iOS poll-option
  direction marks; captioned media). Deviations: raw-body upload instead of multipart (no temp files);
  FTS5 table deferred to Phase 10 (tokenizer choice depends on Hindi/Hinglish retrieval testing).

## Phase 3 — Gemini integration — COMPLETED (2026-12-12)
- **Tasks:** `LLMProvider` protocol; `GeminiProvider` (async, structured output, Pydantic
  re-validation, repair retry, timeouts, backoff on 429/5xx, error categories); `ai_calls`
  telemetry + cost table; prompt registry with shared safety/English/untrusted-data preamble;
  model discovery via `models.list` to confirm model IDs; English-only checker.
- **Acceptance:** unit tests with test-only fake provider; **live** structured test against real
  Gemini passes; health shows `ai_configured: true`; no key in logs/responses (grep check).
- **Result:** `app/ai/` (provider, errors, retries, English check, citation checks, serialiser,
  pricing, `check` CLI), `app/prompts/` (registry, preamble v1, `smoke_summary_v1`, release lock),
  `ai_calls` (migration `0003`). 105 offline tests + 5 live tests pass (text + fast models,
  injection reported not obeyed, telemetry persisted, bad key → auth). Key absent from logs, DB,
  responses, repo and frontend build. Model IDs chosen from live probes (see memory.md).

## Phase 4 — Conversation intelligence + analytics — COMPLETED (2026-12-12)
- **Tasks:** deterministic analytics (per-participant counts, daily/monthly, hour-of-day, response
  gaps, emoji, recurring n-grams/phrases, conversation sessions/periods); chunker with overlap;
  stage 1 per-chunk extraction + merge; message-ID validation; artifact cache; job runner with
  real progress; frontend: stats view + intelligence progress.
- **Acceptance:** analytics tests exact; chunker tests; live stage-1 run on synthetic multi-chunk
  chat with all IDs valid; cache hit avoids second Gemini call.
- **Result:** `app/analytics/` (deterministic stats, version `analytics_v1`, cached in `analytics`),
  `app/jobs/` (persistent in-process runner; interrupted jobs marked failed on restart),
  `app/pipeline/` (token-estimated chunker with overlap and silence-preferring boundaries; stage 1
  per-part extraction + merge; every cited message/participant ID validated before saving; parts
  cached so a retry re-uses finished parts), `artifacts` cache, explicit AI consent
  (`chats.ai_consent_at`), migration `0004`. Frontend: chat tabs (Overview / Statistics /
  Conversation map), measured stats with table views, consent step, live job progress incl.
  rate-limit waits, results with expandable DB evidence. Backend 128 offline + 6 live passed;
  frontend 18 passed. Live run: synthetic chat → 2 parts + merge, ~45 s, all IDs valid, injection
  not obeyed, second request served from cache. Gemini rejected length limits in the response
  schema ("too many states") → limits are enforced server-side only (`app/ai/schema.py`).

## Phase 5 — Individual personality analysis — COMPLETED (roasts live in UI pending quota)
- **Tasks:** stage 2 behavioural extraction, stage 3 synthesis, stage 6 QA for profiles, analysis
  config + hashing, roasts (independent regen), character matching with curated catalogue;
  frontend profile report with evidence drawer and Observed/Interpretation/Fiction labels.
- **Acceptance:** live run produces validated profile with every claim traceable to real message
  IDs; changing roast level reruns only roasts; safety filter tests.

## Phase 6 — Group analysis — COMPLETED (2026-12-12)
- **Tasks:** group profile, roles, collective humour, interaction stats (reply adjacency), awards
  with evidence, pair analysis on request; frontend group dashboard.
- **Acceptance:** live run validated; awards cite evidence; no hierarchy/romance language (QA +
  tests).
- **Implemented:** group portrait + pair jobs, artifact caching, cited claims with Python ID checks,
  server re-reads for evidence, deterministic reply-adjacency counts, consent/map prerequisites,
  separate verdict-style QA with weak-claim labels and filtering, Group dashboard, versioned
  pronoun-safe individual/group/pair prompts, and offline API/schema tests. The 100k analytics
  timing test now passes (8.76s) with bounded per-calculation caches; its threshold is unchanged.
- **Live result:** the synthetic-chat group/pair test passed with
  `GEMINI_TEXT_MODEL=gemini-3.1-flash-lite` (1 passed in 15.48s); group and pair citations were
  validated. An earlier attempt using Gemini 3.6 Flash hit HTTP 429 at pair analysis.
- **Result:** offline checks and the live synthetic group/pair test passed; owner directed the start
  of Phase 7.

## Phase 7 — Fictional Universe Engine — COMPLETED (2026-12-12)
- **Tasks:** universe/tone selection incl. custom; comparative cast assignment in one call;
  character profiles (role, archetype, power, weakness, arc, move, catchphrase, explanation,
  evidence); series title/tagline/genre; storyline + episodes + finale + post-credits;
  compatibility; frontend universe picker, cast view, story view.
- **Acceptance:** live run for ≥ 2 universes on the same chat reuses stages 1–4 (verified via
  `ai_calls`); fiction never claims real events; assignments consistent.
- **Implemented:** genre and tone selection (including named custom settings), comparative cast,
  series setup, fictional season arc, episodes, finale, post-credit scene and five required
  compatibility groupings. Generation requires the existing map and group report, reuses cached
  verified observations when available, validates assignments and evidence IDs, performs separate
  evidence QA, caches by configuration, and returns DB-re-read citations. Added background job/API
  plus the Universe dashboard with progress, retry and evidence display.
- **Verification:** backend 163 passed / 9 live deselected; Ruff, format and strict mypy pass.
  Gemini live test passed for Anime and Sitcom on one synthetic group; `ai_calls` confirmed no
  stage 1 or group work reran. Frontend lint, typecheck, 22 tests and Webpack build pass.

## Phase 8 — Character visuals — BLOCKED (2026-12-12)
- **Tasks:** per-character visual spec; Gemini image generation via provider; storage +
  authenticated serving; portraits, poster, cards, episode covers where practical; graceful
  failure (analysis unaffected); franchise-safety handling.
- **Acceptance:** live image generated and displayed; failure path shows honest error + retry.
- **Implemented:** symbolic visual specifications, on-demand poster and per-character
  portrait jobs, provider image generation with telemetry/retries, format/size validation, private
  chat-scoped storage, session-checked serving, deletion/retention cleanup, visual UI with real
  progress and retry/unavailable states. Added migration `0005` for generated-image metadata.
- **Verification:** backend 167 passed / 10 live tests deselected; Ruff, format, strict mypy pass.
  Frontend lint, typecheck, 22 tests and Webpack production build pass. Storage/API integration
  tests cover private delivery, MIME/path validation and chat deletion. The single live image test
  used a synthetic prompt and was skipped after Gemini denied image access on the free-tier key.
  No image was created; the acceptance criterion requiring a live image displayed remains unmet.
- **Action required from owner:** current Google Gemini free tier has no availability for the
  configured image model. The account owner must decide whether to enable Google AI Studio billing
  after reviewing current pricing. A parent/guardian should review and make that choice where
  applicable. No paid request or billing change has been made. See
  `docs/EXTERNAL_DEPENDENCIES.md`.

## Phase 9 — Chat Wrapped and Lore — COMPLETED (2026-12-12)
- **Delivered:** year-specific group and participant recaps from deterministic analytics; Gemini
  narration contains no generated statistics; monthly activity, participants, emoji and signature
  phrases in the Wrapped UI; cached jobs per year/scope/model/prompt/schema. Lore archive reuses
  conversation-map topics, running jokes, references, nicknames, traditions, interaction patterns,
  incidents and periods, with message evidence re-read from the database. Added Wrapped and Lore tabs.
- **Verification:** backend 169 passed, 11 live tests deselected; Ruff, format and strict mypy pass.
  A separate live synthetic test passed (1 passed) with `gemini-3.1-flash-lite`. Frontend lint,
  typecheck, 22 tests and Webpack production build pass.
- **Phase 8 remains BLOCKED:** Phase 9 proceeded after the owner typed `continue`; this does not
  change the image-tier decision. Phase 10 proceeded after owner review and `continue`.

## Phase 10 — Ask AI — COMPLETED (2026-12-12)
- **Tasks:** FTS5 retrieval (+ embeddings if needed), context expansion, grounded answers with
  cited IDs, "not found" handling, privacy-aware answers; frontend chat-style Q&A with evidence.
- **Acceptance:** retrieval tests; live answers cite valid IDs; out-of-scope question answered
  honestly.
- **Implemented:** FTS5 index with insert/update/delete triggers; safe AND-then-OR token retrieval,
  optional participant filter, adjacent-message context, and bounded top matches. The Ask endpoint
  requires existing Gemini consent, sends only retrieved evidence plus nearby context, validates
  citations against retrieved message IDs, and returns database-re-read evidence. Added an Ask AI
  tab with consent, participant filter, conversation history and expandable citations.
- **Verification:** backend 173 passed, 12 live tests deselected by default; Ruff, format and strict
  mypy pass. The synthetic live Ask test passed with `gemini-3.1-flash-lite` and valid citations.
  Frontend lint, typecheck and 22 tests pass. Phase 8 remains blocked pending image-tier access.

## Phase 11 — Complete frontend and UX — COMPLETED (2026-12-12)
- **Tasks:** polish full journey, regeneration controls, progress, empty/error/retry states,
  responsive + accessibility pass, share views excluding private quotes, Playwright E2E.
- **Acceptance:** E2E journey passes against real backend; axe/keyboard checks; mobile layouts
  reviewed in browser.
- **Implemented:** Playwright journey (`frontend/e2e/`) with axe-core scans on every tab plus dark
  mode, skip-link keyboard check, mobile overflow/active-tab checks; quote-free print view; retry
  states for group/pair/Lore/Wrapped; Wrapped narration regeneration (`regenerate` flag, atomic
  artifact replacement); contrast and landmark fixes; mobile tab strip and Ask form fixes.
- **Verification:** backend 174 passed / 12 live deselected; Ruff, format, strict mypy pass.
  Frontend lint, typecheck, 23 unit tests, Webpack build and the Playwright E2E pass. Mobile
  screenshot reviewed. E2E runs with AI disabled; AI flows in the browser with live Gemini are
  Phase 12 work. Phase 8 remains blocked.

## Phase 12 — Integration, security, production readiness — COMPLETED (deploy target awaiting owner)
- **Tasks:** full journey with real Gemini; large export test; malformed files; API failure
  injection; privacy/deletion verification; rate limiting; security review; performance; all
  tests/lint/types/builds; deployment docs (target chosen with owner).
- **Acceptance:** all 20 completion criteria in `goal.md` §12 verified or explicitly marked
  unverifiable with reason.
- **Done:** rate limiting, security headers, on-disk deletion guarantees, large-export performance
  (linear phrases, bulk FTS, background statistics), failure-injection and privacy tests, live
  browser journey on real Gemini (synthetic data) with four bugs found and fixed,
  `docs/DEPLOYMENT.md`, `docs/COMPLETION_CRITERIA.md` (all 20 verified; not deployed).
- **Verification:** backend 202 passed / 12 live deselected; Ruff, format, strict mypy pass.
  Frontend lint, typecheck, 28 unit tests, Webpack build and Playwright E2E pass.

## Owner requests after Phase 12 (2026-12-12) — DONE
- Cloudflare quick-tunnel deploy, speed (flash-lite), role cap, rename to S.E.E.N., themes, hover
  effects: see CHANGELOG.
- Tabs merged (Overview + statistics; Group story = map/group/Wrapped/lore) and universe stories
  made detailed (prompt v2, schema v2). Verified: backend 216 passed / 12 live deselected, Ruff,
  format, mypy; frontend lint, typecheck, 28 unit tests, build, E2E; live flash-lite run on the
  fictional chat (group + universe ready, 5 episodes, every cast member spotlit).
