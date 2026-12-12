# memory.md — Persistent Development Context

_Last updated: 2026-12-12, Phase 12 completion checkpoint._

## Current state
- **2026-12-12 (latest):** image generation options removed from the UI at the owner's request
  (Universe tab: poster panel and character portrait buttons; `getVisual`/`startVisual` gone from
  `src/lib/api.ts`). Backend visuals routes/job/tables still exist, unused by the site.
- **2026-12-12 (latest):** speed — job runner runs up to `JOB_CONCURRENCY`=3 jobs at once with
  per-chat lanes (`app/jobs/runner.py`); over-long citation lists trimmed everywhere
  (`keep_first`), removing the most common repair turn; frontend caches chat/stats/messages per
  page session and fetches them in parallel on Overview (`src/lib/api.ts` `cachedGet`). Measured
  on the tunnel: Overview data ready at ~0.38 s (was ~1.4 s).
- **2026-12-12 (latest):** tabs are Overview (with statistics) · Group story (map / group /
  Wrapped / lore switcher, `src/components/story/group-story.tsx`, hash = section) · People ·
  Universe · Ask AI; old routes redirect in `next.config.ts`. Universe prompt v2 / schema v2:
  backstories, multi-paragraph world/conflict/arc/finale, 5–10 episodes with spotlight, key scene,
  cliffhanger; Python checks spotlight coverage and minimum lengths (`app/pipeline/universe.py`).
  Older universes need regenerating. Group citation lists over 8 are trimmed (`keep_first` in
  `intelligence_schema.py`).
- **2026-12-12 (latest):** product renamed **S.E.E.N. — Summarising Everything Everyone
  Neglected** (UI, tab titles, API title, README, AGENTS; `_preamble_v1.md` keeps the old name
  because released prompts are immutable). Theme is now a light social-app look (dark was tried and reverted) with chat-bubble results and composer-style inputs (owner asked for "like WhatsApp,
  Instagram and other social media"; original, no platform logos/branding): see `docs/ARCHITECTURE.md`. Preview without touching real
  data: `.claude/launch.json` `frontend-preview` (:3200, BACKEND_URL :8200); the :8200 backend must
  be started from a shell (macOS Documents permission), with DATA_DIR in the scratchpad. Stop the
  :3200 dev server before `npm run test:e2e` (Next refuses a second dev server in one folder).
  Live production calls from a script need the session cookie passed by hand (it is Secure).
- **2026-12-12 (latest):** less repetition — per-chat cap of 2 people per catalogue character and
  per archetype word (`app/pipeline/variety.py`, prompts `personality_v3` / `character_match_v3`),
  slimmer profile schema, duplicated page content removed. Production redeployed; old profiles
  need regenerating. See CHANGELOG.
- **Phases 0–7 and 9–12 COMPLETED (Phase 12: not deployed; hosting target awaits the owner). Phase 8 BLOCKED.** Visual generation, secure storage, routes, and UI are
  implemented; live image creation is unavailable to the current free-tier Gemini key. The text
  universe remains usable. Do not make paid image requests or enable billing. Phase 9 proceeded
  independently after the owner typed `continue`; the image-tier decision remains open. Phases 10
  (Ask AI) and 11 (frontend/UX) are complete; wait for owner review and `continue` before Phase 12.
- Work happens on local branch **`develop`** (created Phase 0; `main` untouched). Nothing pushed.
- Working: upload a WhatsApp `.txt` (consent, 50 MB cap) → parsed participants/messages stored →
  chat page with tabs: Overview (participants, parse report, message browser, delete), Statistics
  (measured, no AI), Conversation map (stage 1 AI, explicit consent, live job progress, evidence).
  **The owner's real export has NOT been sent to Gemini** (only fictional data so far); its local
  statistics were checked in aggregate (sums consistent) and the chat deleted again.
- Gemini key in `backend/.env` (2026-12-12): accepted by `models.list` (70 models, incl.
  gemini-2.5-*, gemini-3.x flash/pro previews, gemini-*-latest aliases, image models
  gemini-2.5-flash-image / gemini-3.x-*-image, gemini-embedding-001/2). Key is 53 chars, not `AIza…`
  format — fine. **Owner chose the FREE tier (2026-12-12).** Consequences to honour:
  - Consent/upload copy (Phase 3+, before any AI call) must say messages are sent to Google Gemini
    and that on the free tier Google may use them to improve its products.
  - Low free-tier rate limits: minimise calls (batch/cached stages), handle 429 with backoff and a
    clear "rate limited, retrying" job state; never fake results while waiting.
  - Image generation is unavailable to the current free-tier key (verified in Phase 8). Keep the
    UI unavailable state honest unless an account owner chooses and enables a billing tier.
- Real export verified (2026-12-12): one iPhone group export in `private_samples/` (gitignored).
  Check it with an aggregate-only script — never print names or text.

## Repository facts
- Remote: `origin` → github.com/aaryan4345/Chatter-Box, default branch `main`.
- `LICENSE` MIT © 2026 Aaryan Gupta (original, unchanged).
- Layout: `backend/` (FastAPI), `frontend/` (Next.js), `docs/`, `data/` (runtime, gitignored),
  `.claude/launch.json` (desktop preview pane configs).

## Environment (verified 2026-12-12)
- macOS 26.5.2 arm64, 16 GB. Python 3.15.2 (python.org framework) — venv at `backend/.venv`.
  Python's sqlite3 lib is 3.53.4 with FTS5. Node 26.15 / npm 11.21. No Docker/Postgres/Redis/brew/gh.
- npm registry occasionally times out (first `npm install` hit ETIMEDOUT; retry worked). Use
  `--fetch-retries=5` if it recurs.
- **macOS privacy (TCC) blocks the Claude desktop preview pane from starting the backend**:
  Python can't read `backend/.venv/pyvenv.cfg` under ~/Documents when launched by the pane
  (`PermissionError`). The frontend config works. Workaround: run uvicorn from the agent's Bash
  tool (background). Optional owner fix in `docs/EXTERNAL_DEPENDENCIES.md`.
- Gemini key configured in `backend/.env` (free tier).
- The Browser pane, when hidden, throttles the page: load timings there are meaningless. Show the
  pane (`show_pane preview`) before measuring. Production build check: chat data requested ~0.37 s
  after navigation.

## Gemini facts (verified live 2026-12-12, free tier)
- SDK `google-genai==3.9.0` (uses the `httpx2` fork internally). SDK default API version is `v1`,
  where preview/alias models 404 → we set `GEMINI_API_VERSION=v1beta`.
- Probed with tiny calls: `gemini-3.5-flash` OK ~2 s (served as `gemini-3.6-flash`; default TEXT),
  `gemini-3.5-flash-lite` OK ~1.5 s (default FAST), `gemini-3.8-flash` OK but ~30 s per call,
  `gemini-flash-latest` → 3.8-flash. **Pro models (`gemini-pro-latest`, `gemini-3.1-pro-preview`):
  429 with limit 0 on free tier.** `gemini-2.5-*`: 404 "no longer available to new users".
- Smoke call cost: ~1000 input tokens; text model ~1000 thinking tokens and ~12 s; lite 0 thinking.
- 429 body: `QuotaFailure.violations[].quotaId` (…PerMinute… / …PerDay…) + `RetryInfo.retryDelay`
  ("7s"). Daily or > `AI_MAX_RETRY_WAIT_S` → `quota_exhausted` (no retry). Bad key → 400
  INVALID_ARGUMENT reason `API_KEY_INVALID` → `auth`.
- `response_json_schema` accepts Pydantic `model_json_schema()` incl. `additionalProperties:false`
  and `pattern`, **but `maxLength`/`maxItems` on a big schema → 400 "schema produces a constraint
  that has too many states for serving"** (verified 2026-12-12 on the intelligence schema).
  `app/ai/schema.serving_schema()` strips those two keys from what is sent; Pydantic still
  enforces them (violation → repair turn → `invalid_output`).
- Stage 1 live cost (150-message fictional chat, 2 parts + merge): ~12.4k input, ~5.2k output,
  ~7.8k thinking tokens, ~45 s total; each call 13–18 s on `gemini-3.5-flash`.
- Provider owns retries (SDK default never retries API errors). Repair = one extra turn with field
  paths + messages only (`include_input=False`). `StructuredRequest.extra_checks` feeds the same
  repair (used for citation validation). `Verbatim` (Annotated marker) exempts quote/name fields
  from the English check.
- Live tests: `pytest -m live` (deselected by default to save free quota).

## Pinned versions (Phase 1)
Backend: fastapi 0.168.0, starlette 1.10.0, uvicorn 0.56.0, pydantic 2.14.4, pydantic-settings
2.16.4, sqlalchemy 2.1.10, alembic 1.20.1, python-multipart 0.0.34; dev: pytest 9.2.0, httpx 0.29.0,
ruff 0.17.7, mypy 2.4.1. Frontend: next 16.5.1, react 19.3.1, tailwindcss 4.3.3, typescript 5.9.3,
eslint 10.17, vitest 5.1.2, jsdom 31.2, @testing-library/react 16.3.3, @types/node ^24.

## Architectural decisions (rationale in docs/ARCHITECTURE.md)
1. Monorepo: `backend/` (FastAPI) + `frontend/` (Next.js). No microservices.
2. SQLite (WAL, FTS5) via SQLAlchemy 2 **sync** sessions + Alembic; Postgres-compatible schema.
   Migration ids are hand-renamed to `000N`. Auto-migrate on startup (`AUTO_MIGRATE`).
3. Background jobs (Phase 4): persisted `jobs` table + in-process asyncio worker.
4. Anonymous sessions: `cu_session` cookie (HttpOnly, SameSite=Lax, Secure in prod), SHA-256 hash
   stored; unknown/forged tokens get a fresh session. Dependency: `app.api.deps.CurrentSession`.
5. Browser → Next.js `/api/*` rewrite → backend (`BACKEND_URL`, server-side only). Same-origin.
6. Raw upload bytes never stored; default retention 7 days.
7. Stable IDs: participants `p<n>`, messages `m<ordinal>`, UUIDs for chats.
8. Gemini via `google-genai` behind `LLMProvider`; model IDs from env, confirmed via `models.list`.
9. Prompts versioned as files; cache keys = prompt+schema version+model+config hash.
10. Ask AI retrieval: FTS5 first. Character matching: curated catalogue only.
11. Errors: `{"error":{category,message,request_id,details?}}`. Unexpected exceptions handled in
    `RequestContextMiddleware` (not a FastAPI `Exception` handler) so the request ID survives.
12. Logging: JSON to stdout; request_id set by a LogRecord factory; only exception *type* logged.
13. Design system: paper/ink palette + one signal accent (`--signal`), light/dark via
    `prefers-color-scheme`; Fraunces display, Geist sans/mono; tokens in `frontend/src/app/globals.css`.

## Open decisions / owner input pending
- Whether the owner wants their real export run through Gemini (free tier ⇒ Google may use it).
  Not done without an explicit yes; the UI consent step is the normal way.
- Deployment: **live on this Mac at the permanent free address https://<mac>.<tailnet>.ts.net (see `deploy/mac/chat-universe.sh status`)
  via Tailscale Funnel** (owner, 2026-12-12; owner signed in to Tailscale and approved Funnel). The
  marker `~/.chat-universe/use-tailscale` selects it; the old Cloudflare quick tunnel is stopped and
  remains the fallback without the marker. `deploy/mac/chat-universe.sh status` prints the address.
  Test the public path from this Mac with `--resolve host:443:<IP from dig @1.1.1.1>` (local
  lookups go through the tailnet instead).

## Parser facts (Phase 2)
- `app/parsing/` pure; version `whatsapp_txt_v1` stored per chat. Message IDs `m<ordinal>` count
  every line incl. system notifications; participant IDs `p<n>` by first message.
- System-event phrases are English-UI only; other UI languages fall back to "header without
  `Name:` = system". iOS notifications come as `<group name>: <LRM>event` — group name excluded
  from participants and used as subject fallback.
- iOS specifics seen in the real export: poll options prefixed with LRM per line; captioned media
  as `<caption> <LRM>image omitted` (→ MEDIA, caption kept); "pinned a message" / "joined using a
  group link" notifications sometimes timestamped out of order (harmless; no warning).
- Contact names containing ": " are split at the first ": " (documented limitation).
- Date order: 4-digit first part → YMD; any part > 12 decides DMY/MDY; else chronology score;
  else DMY + `date_order_ambiguous` warning (not raised when day == month everywhere).
- Timestamps stored naive (exporter-local, as written). Session/created/expires times are UTC.
- Source files must keep invisible chars as `\uXXXX` escapes (the Write tool once turned escapes
  into literal characters; Ruff RUF001 catches it).
- FTS5 retrieval index implemented in Phase 10 migration `0006`; no embeddings service is used.

## Known problems / tech debt
- Starlette warns that using `httpx` with its TestClient is deprecated (suggests `httpx2`). Harmless
  for now; revisit when changing test client deps (verify the package first).
- Next.js `/api` rewrite buffers bodies; `experimental.proxyClientMaxBodySize: "64mb"` set (keep
  above `MAX_UPLOAD_MB`). Experimental flag — re-check on Next upgrades.
- Upload runs synchronously within the request (~12 s for 50 MB). Fine now; Phase 4 job runner
  could move it to background if needed.
- Rate limits are in memory, per process: run one backend process (see docs/DEPLOYMENT.md).
- `next build` prerenders `/` statically; fine now, revisit when pages need per-session data.

## Commands
See `AGENTS.md` → Commands (all verified in Phase 1).

## Phase 4 facts
- Stage 1 = `app/pipeline/intelligence.py` (`IntelligenceStage`), job kind
  `conversation_intelligence`; parts saved as `conversation_intelligence_part` artifacts (subject
  `part:<first>-<last>:ctx<n>`), final as `conversation_intelligence` (prompt version
  `conversation_intelligence_v1+conversation_merge_v1`, config hash `chunk<N>-ov<M>`).
- Chunk size `INTELLIGENCE_CHUNK_TOKENS` (default 100k est. tokens), overlap
  `INTELLIGENCE_OVERLAP_MESSAGES` (40). Overlap rows carry `"ctx":true`.
- Job runner: one job at a time; `JobRunner.wake()` is thread-safe; its asyncio.Event is created in
  `start()` (two TestClients in one test otherwise share a wrong loop).
- Frontend chat routes share `app/chats/[chatId]/layout.tsx` → `ChatShell`, which must ALWAYS render
  `{children}` (Next 16 instant-navigation validation drops segments otherwise). Context gives
  `chatId` immediately and `chat` (nullable) once loaded.
- `/api/config` now includes `ai_tier` (drives the consent wording).

## Exact next steps (Phase 5)
1. Stage 2 behavioural extraction per participant (participant's messages + context per chunk,
   stage-1 summary as background) → `Observation`s with message IDs; validate IDs; cache per
   (participant, config).
2. Stage 3 personality synthesis from observations; stage 6 QA pass for profiles; analysis config
   + hashing (roast level etc.) so changing roast level reruns only roasts.
3. Roasts (independent regeneration); character matching against a curated catalogue only.
4. Frontend: profile report with evidence drawer and Observed / Interpretation / Fiction labels.
5. Free-tier budget: per-participant calls multiply fast (24 people in the owner's sample) — use
   the fast model for extraction where quality holds; measure tokens per participant first.

## Phase 5 facts / open items (2026-12-12)
- Free-tier daily quota ran out during the browser run (roasts step → `quota_exhausted`, shown
  honestly with retry). Retry Asha's roasts in the UI once quota resets to finish UI verification.
- Resolved in Phase 6: active individual prompts v2 require the participant's name or they/them;
  released v1 prompts remain unchanged. Group/pair prompts similarly avoid pronoun guesses.
- `behaviour_merge_v1` not yet exercised live (fictional chat fits one part).
- Dev console shows Next 16 "instant navigation" warnings for stats/map routes (pre-existing).
- Live cost per person ~46k tokens, 8 calls, ~100 s; owner's sample has 24 people → budget.

## Phase 6 checkpoint (2026-12-12)
- Added `backend/app/pipeline/group.py`: group portrait, evidence-backed roles/awards, deterministic
  reply adjacency, and on-demand pair analysis. Both require consent + the stage-1 map, cache by
  prompt/schema/model, validate message and participant IDs before save, and re-read evidence on
  API reads. Group portrait rejects direct chats. No migration needed.
- Added version-pinned group/pair analysis and claim-QA prompts. The QA stage reviews each claim
  against cited messages; unsupported, contradicted, duplicate, inappropriate, and deterministically
  blocked claims are removed, while weak-evidence claims remain labelled. Required overview/pair
  dynamic claims must pass. `/group` includes job states, evidence expansion, reply connections,
  and pair selection.
- Active individual prompts are now v2 for behaviour extraction/merge, profile synthesis, character
  matches, roasts, and QA. They require names or they/them pronouns. Group and pair prompts also
  prohibit pronoun guesses. No pinned prompt was edited.
- `compute_analytics` uses bounded memoization scoped to one calculation for repeated text metrics;
  it does not retain message text between requests. The unchanged 100k-message performance test now
  passes in 8.76s.
- **Verification:** backend Ruff/format/mypy clean; full offline suite 157 passed, 8 deselected;
  frontend lint/typecheck and 22 tests pass; production build passes with Webpack. Default
  Turbopack cannot start a CSS worker in this environment.
- **Live verification (2026-12-12):** first attempt on the synthetic chat completed map, group
  analysis, claim QA and group evidence assertions, then hit HTTP 429 on pair analysis using Gemini
  3.6 Flash. Retried with `GEMINI_TEXT_MODEL=gemini-3.1-flash-lite`; the complete group/pair test
  passed (1 passed in 15.48s), including pair evidence validation. No private export was sent.
- **Exact next step:** present the Phase 7 report for owner review. Keep Phase 8 unstarted until the
  owner reviews the report and types `continue`.

## Phase 7 checkpoint (2026-12-12)
- Added selectable Anime, Superhero, Sitcom, Fantasy kingdom, Horror movie, School drama, and
  named custom universes, plus Comedy, Drama, Dark comedy, Epic, and Balanced tones.
- Added one comparative cast and story generation job: assignment roles/archetypes/powers/weaknesses/
  arcs/moves/catchphrases, a series setup, season outline, episodes, finale, post-credit scene, and
  five compatibility groupings. It requires the stored map and group portrait, reuses verified
  observations, validates participant coverage and visible evidence IDs, runs a separate claim QA,
  and returns database-re-read evidence. No migration was needed.
- Added `/api/chats/{id}/universe`, job dispatch, and the Universe dashboard with configuration,
  progress/retry, evidence, cast and story views. All storyline content is labeled fiction.
- **Verification:** backend Ruff, format and strict mypy pass; 163 offline tests passed, 9 live
  tests deselected. The live Gemini test passed on a synthetic 12-message group: Anime and Sitcom
  both completed with `GEMINI_TEXT_MODEL=gemini-3.1-flash-lite`, and telemetry confirmed the map and
  group stages did not rerun. Frontend lint, typecheck, 22 tests and `next build --webpack` pass.
  Default Turbopack build cannot bind its CSS worker in this environment. No private export was sent.
- **Exact next step (Phase 8):** define and store per-character visual specs, add image generation
  behind the provider, serve generated images through the session-protected backend, and implement
  the portrait/poster/card UI with an honest retryable failure state. Verify a real generated image
  using only synthetic chat content; if free-tier image generation is unavailable, report it and
  keep the feature visibly unavailable.

## Phase 8 checkpoint (2026-12-12)
- Implemented provider image generation with retry/error classification and metadata-only telemetry;
  visual jobs for on-demand group posters and individual character portraits; deterministic shared
  visual direction and symbolic specs that exclude participant names and message quotes; 15 MB image
  validation; private per-chat UUID storage; session-protected image reads; deletion on chat delete,
  delete-all and retention expiry; Universe UI controls, progress, visual specs and retry/unavailable
  states. Added migration `0005` for image metadata.
- **Offline verification:** backend Ruff, format, strict mypy; 167 tests passed, 10 live tests
  deselected. Frontend lint, typecheck, 22 tests and Webpack production build pass.
- **Live image result:** one minimal synthetic illustration prompt was sent to the configured Gemini
  image model; the API reported access/quota unavailable on the chosen free tier, so the live test
  skipped. No image was produced or persisted. Google lists no free-tier availability for
  `gemini-3.1-flash-image`. No paid call was made.
  - **Exact next step:** ask the account owner (and a parent/guardian if required) to decide whether to
  enable Google AI Studio billing after reviewing current pricing, or keep images unavailable. Only
  after an authorized billing-tier change, rerun `tests/live/test_visual_live.py`, then the Phase 8
  acceptance UI/storage verification. Phase 9 is complete and was allowed to proceed independently.

## Phase 9 checkpoint (2026-12-12)
- Added group and individual yearly Wrapped jobs. Python analytics computes all figures from only
  the selected year and optional participant; Gemini returns the headline, sentence and highlight.
  Cache identity includes the year, scope, active analytics version, prompt, schema and model.
- Added the Lore archive with map topics, jokes, references, nicknames, traditions, habits, incidents
  and periods. Every cited message is re-read from the database and returned with its evidence.
- **Offline verification:** 169 backend tests passed, 11 live tests deselected; Ruff, format, strict
  mypy clean. Frontend lint, typecheck, all 22 tests and Webpack production build pass.
- **Live verification:** one synthetic recap completed successfully with `gemini-3.1-flash-lite`
  (HTTP 200; 571 input and 45 output tokens). No personal export was used.
- **Exact next step:** owner review; after `continue`, start Phase 11 frontend and UX completion.
  Keep Phase 8's image generation access item open in `docs/EXTERNAL_DEPENDENCIES.md`.

## Phase 10 checkpoint (2026-12-12)
- Added migration `0006` for an external-content FTS5 message index synchronized by database
  triggers. Search uses quoted English/Hinglish/Unicode tokens, AND then OR fallback, optional
  participant filtering, up to eight matches, and one neighboring message on either side.
- Ask AI requires consent, sends only retrieved evidence and the question to Gemini, validates all
  citations against retrieved IDs, and reloads displayed evidence from the database. No-match
  questions skip Gemini. No real export was used in the live test.
- **Verification:** 173 backend tests pass; 12 live tests are deselected by default. Ruff, format,
  strict mypy, frontend lint/typecheck, 22 frontend tests, and Webpack production build pass. The
  live synthetic Ask test passes with `gemini-3.1-flash-lite` (753 input, 40 output tokens).
- **Exact next step:** after owner review and `continue`, begin Phase 11 frontend and UX completion.
  Phase 8 remains blocked; do not change the image billing decision.

## Phase 11 checkpoint (2026-12-12)
- **This checkout is a copy** (`Chatter-Box-codex copy`): `backend/.venv/bin/*` scripts point at the
  original `…/GitHub/Chatter-Box/backend/.venv` and fail with "bad interpreter". Run backend tools as
  `PYTHONPATH="$PWD/.venv/lib/python3.15/site-packages:$PWD" /Library/Frameworks/Python.framework/Versions/3.15/bin/python3 -m pytest`
  (same for `ruff`, `mypy`, `uvicorn`) from `backend/`, or recreate the venv (needs network).
- Playwright E2E: `frontend/playwright.config.ts` starts the backend that way on :18331 (AI disabled
  via blank key, DB `/tmp/chatter-box-phase11-e2e.sqlite`) and `next dev` on :18332. Delete the DB
  file before a run for a clean state. Chromium 1248 is installed in `~/Library/Caches/ms-playwright`.
- Quote-free sharing = `ShareSafePrint` + `@media print` rules in `globals.css` that hide `details`,
  `[data-private-evidence]`, controls, header/footer and tabs. All message evidence must stay inside
  `<details>` or carry `data-private-evidence`. Only Verbatim schema fields are names/nicknames.
- Wrapped regeneration: `regenerate` request flag → job param → `replace_artifact` (delete + insert
  in one transaction). State priority: queued/running > ready > failed.
- **Exact next step:** owner review; after `continue`, Phase 12 (full journey with real Gemini,
  large export, failure injection, privacy/deletion verification, rate limiting, security review,
  deployment target chosen with owner). Phase 8 stays blocked on the image billing decision.

## Phase 12 checkpoint (2026-12-12)
- Rate limiting: `app/core/rate_limit.py` (pure ASGI, in memory). Inside `RequestContextMiddleware`
  so 429s carry request IDs. A cookie-less first request counts only toward IP limits.
  `TRUSTED_PROXY_HOPS` reads `X-Forwarded-For` from the right; Next.js passes a client's XFF
  through unchanged (`req.headers['x-forwarded-for'] ??= remoteAddress`), so never trust the
  left-most entry.
- Security headers in `frontend/next.config.ts` (CSP without nonces, so pages stay static);
  `nosniff` and `no-store` on every API response (`core/middleware.py`).
- Deletion: `PRAGMA secure_delete=ON`; `scrub_after_delete()` runs FTS `optimize` and
  `wal_checkpoint(TRUNCATE)` after deletes. FTS5 `secure-delete` was rejected (deleting a 150k-message
  chat went from 0.7 s to 13 s). The DB file does not shrink (VACUUM is an operator task).
- Large exports: 48 MB / 613k messages → upload 16–17 s, statistics about 60 s in the background
  (`precompute_analytics` after upload; GET returns 202 above 20k messages until ready), delete 4 s,
  about 1 GB backend RAM. Per-chat analytics lock in `services/analytics.py`.
- **Tailwind in production builds needs `frontend/postcss.config.mjs`** (`@tailwindcss/postcss`).
  Turbopack dev uses `@tailwindcss/turbopack`. The E2E runs on `next dev`, so it cannot catch a
  broken webpack build: after `next build --webpack`, check the CSS is about 38 KB (not about
  27 KB) or look at the page.
- Universe compatibility: pairings rejected by evidence review are omitted (`UniverseStored`
  allows 0–7; generation still asks for 5+). The UI lists missing kinds.
- Live journey (synthetic `friday_crew` chat, flash-lite): everything passed after the fixes. AI
  text sometimes uses "his" for fictional characters in the universe output, while profiles use
  they/them. Wrapped narration validation flakes about 1 in 5 (retry works). Back-to-back
  `pytest -m live` runs hit free-tier per-minute limits; run live tests one file at a time.
- **Exact next step:** owner review of the Phase 12 report. Open owner decisions: hosting target,
  image billing (Phase 8), and whether to run the real export through Gemini. No further plan
  phases are defined after 12.

## Deployment checkpoint (2026-12-12, after Phase 12)
- Owner chose Cloudflare, then "Tunnel + this Mac" with their own domain. Cloudflare Containers
  were rejected: ephemeral disk, and SQLite on an R2 FUSE mount is unsafe.
- `deploy/mac/chat-universe.sh build|start|stop|status`: backend 127.0.0.1:8100 (production,
  1 worker, TRUSTED_PROXY_HOPS=1), Next 127.0.0.1:3100, tunnel, caffeinate. State in
  `~/.chat-universe/` (data, logs, run, bin/cloudflared, tunnel-token). The script rebuilds the
  frontend when the backend URL it was built for changes (`run/built-for`).
- Local production run verified: health `environment: production`, API docs 404, CSP present,
  cookie HttpOnly + Secure + SameSite=Lax, ports bound to 127.0.0.1 only.
- cloudflared 2026.12.0 in `~/.chat-universe/bin`: the release notes' hash is the **binary's**
  hash, though it is labelled with the .tgz name.
- **Exact next step:** once the owner reports the token file and public hostname are set up:
  `stop`/`start`, check `tunnel.log` for a registered connection, then verify through the
  owner's hostname: health, headers, cookie, that `X-Forwarded-For` gives the visitor IP (confirm
  TRUSTED_PROXY_HOPS=1), and a synthetic upload and delete.
- Update (same day): the owner has no Cloudflare account or domain, so we are running a **quick tunnel**
  (no token file → quick mode). Verified end to end through Cloudflare. XFF measured: the visitor
  IP is right-most, a forged value is left, plus CF-Connecting-IP → `TRUSTED_PROXY_HOPS=1` is confirmed.
  A new quick-tunnel hostname took ~75 s to resolve. To move to a stable domain later: owner
  creates an account and domain, saves the token file, then `stop`/`start` (the script switches to
  named mode).

## Speed checkpoint (2026-12-12)
- Page loads are fine (server under 13 ms; through Cloudflare 0.15–0.9 s). The browser pane, when
  hidden, throttles timers, so a page there can look stuck for about 10 s: measure with headless
  Playwright instead. Locally over HTTP/1.1, pages that prefetch many tabs wait about 0.3 s
  (connection limit); visitors get HTTP/2 via Cloudflare.
- The real slowness was Gemini: production used the default `gemini-3.5-flash`, which on the
  free tier ran into 180 s timeouts, 5xx errors and `quota_exhausted`. The deploy script now
  defaults to `gemini-3.1-flash-lite` (unless `.env` sets models). Cache keys include the model,
  so profiles made with 3.5-flash are hidden after the switch.
- The profile job runs `_matches` and `_roasts` concurrently via `_together()` (TaskGroup, unwraps
  the ExceptionGroup so the JobError/AIError category survives).
- Possible next speed-ups, not done: edge caching of `/_next/static` (needs a named tunnel and
  domain; quick tunnels return `cf-cache-status: DYNAMIC`); fewer invalid first answers from
  flash-lite (prompt or schema tuning, as new prompt versions).

