# Changelog

## 2026-12-12 — Ask AI no longer crashes on some questions
- Ask AI rejected answers that cited a nearby "context" message the AI had been shown, and after
  two rejections the server crashed with "Something went wrong on our side". Citations of any
  message the AI was shown are now accepted (still checked against the database).
- If an answer still can't be backed by the messages, Ask AI says so and suggests rephrasing.
  AI service problems during a request (busy, out of allowance, timeout) now show their clear
  message instead of a generic crash. Three new tests; live check on a fictional chat: the
  question that crashed is now answered with 7 verified citations.

## 2026-12-12 — Back to light mode
- At the owner's request the site is light again (the earlier soft lavender palette). The chat
  bubbles and composer-style typing bars stay: incoming bubbles are light grey so they show on
  white cards, quoted messages are white bubbles with a thin border, your Ask AI question stays a
  green bubble. AA contrast scan passes.

## 2026-12-12 — Permanent free web address
- The site now runs at https://<mac>.<tailnet>.ts.net (see `deploy/mac/chat-universe.sh status`) through Tailscale Funnel
  (free) instead of a temporary trycloudflare.com address that changed on every tunnel restart.
- `deploy/mac/chat-universe.sh` gains a Tailscale mode (marker file
  `~/.chat-universe/use-tailscale`); `status` prints the address and `stop` turns Funnel off.
  The Cloudflare quick tunnel remains the fallback.
- Checked that Funnel passes the visitor's real IP in `X-Forwarded-For` (forged entries are
  dropped), so rate limiting stays correct with `TRUSTED_PROXY_HOPS=1`.

## 2026-12-12 — Dark mode and chat-style boxes
- The whole site is now dark (always, by the owner's choice): near-black background, dark cards,
  light text, retuned accents. Contrast still passes the WCAG AA scan in the e2e test.
- Places you type (Ask AI, dropdowns, the universe name field) are rounded chat "composer" bars.
  Ask AI has a round send button, and Return sends (Shift+Return adds a line).
- Results are chat bubbles: findings, observations, traits, roasts, map items, group claims and
  universe cards are incoming bubbles with a tail; your Ask AI question is a green outgoing bubble;
  quoted chat messages are small bubbles.

## 2026-12-12 — "Evidence checked" removed
- At the owner's request the Universe tab no longer shows the "Evidence checked · N messages"
  dropdown under cast cards and pairings, and group claims no longer carry an "Evidence checked"
  tag ("Limited evidence" still shows when the review found weak support). Citations are still
  validated and reviewed before anything is saved; only the display is gone.

## 2026-12-12 — Image generation options removed
- At the owner's request the Universe tab no longer offers artwork: the "Create the cast poster"
  panel, the per-character "Character portrait" buttons and the note about Gemini image access
  are gone, along with the frontend's visuals API client. The backend `/visuals` endpoints and
  job remain but nothing in the site calls them (Phase 8 stays blocked; no image requests are made).

## 2026-12-12 — Faster site
- Up to three AI jobs run at once (`JOB_CONCURRENCY`, default 3), so one chat's universe no
  longer waits behind another chat's profiles. Jobs that read each other's results still take
  turns: one job per chat and kind, and a chat's profile and roast jobs share one lane (they keep
  roles varied across people).
- Over-long evidence lists from the AI are trimmed to the allowed number in the conversation map
  and profiles too (the most common reason for a second "repair" AI call, 37 of the failures in
  the server log). Every kept message ID is still checked against the database.
- The chat page asks for the chat, its statistics and its messages at the same time instead of
  one after another, and keeps them for the session (they never change after upload): through the
  Cloudflare tunnel the Overview's data arrives in ~0.38 s instead of ~1.4 s, and returning to the
  Overview is instant. AI progress is never cached.

## 2026-12-12 — Universe creation fails less often
- On a real chat, "Create universe" failed with "The AI returned a result that failed our checks".
  The banned-words safety check matched everyday phrases ("a couple of days", "crush the plan",
  "status update") and its repair note didn't say which word to change. It now matches only the
  romantic, social or sensitive senses (in universes and group analysis) and names the words to
  rewrite.
- If the evidence review rejects a character, the cast is generated once more before the job
  fails; only reviewed claims are ever saved.

## 2026-12-12 — Social-app theme
- At the owner's request ("like WhatsApp, Instagram and other social media platforms") the pirate
  look became a clean social-app style: soft background with colour glows, a faint chat-icon
  doodle pattern and floating reaction emojis; white rounded cards; pill buttons with a pink→violet
  gradient; tabs as filter chips; the home intro as chat bubbles; feature cards with story-ring
  icons; a profile-style chat header (initials avatar in a gradient ring, message/people counts);
  gradient chart bars; Ask AI questions as sent bubbles; sticky header. Original styling — no
  platform's logo, icons or exact brand colours. Fonts: Plus Jakarta Sans + Geist.
- Contrast checked by the e2e accessibility scan (AA).

## 2026-12-12 — Fewer tabs, deeper universe stories
- Chat tabs are now **Overview · Group story · People · Universe · Ask AI**. Overview includes the
  measured statistics (`#statistics`). Group story holds Conversation map, The group, Wrapped and
  Lore behind a section switcher, with the chosen section kept in the address (`/story#lore`).
  The old addresses (`/stats`, `/map`, `/group`, `/wrapped`, `/lore`) redirect there through
  `next.config.ts`.
- Universe stories are much richer (prompt `universe_creation_v2`, `universe_schema_v2`): each
  character gets a fictional backstory; the world, central conflict, season arc and finale are
  multi-paragraph; the season has 5–10 connected episodes, each with a logline, 2–3 story
  paragraphs, the characters it spotlights, a key scene and a "next time" cliffhanger. Python
  checks that every cast member leads at least one episode (casts up to 12) and that the prose
  isn't thin (minimum lengths); a short answer gets one repair turn. A live run on the fictional
  chat gave 5 episodes of about 1,000 characters each. Universes made before this show as not
  started and need generating again.
- More reliable group analysis: over-cited evidence lists are trimmed to their first 8 distinct
  IDs (each one still checked against the database) instead of failing the whole answer; the
  forbidden-language check names the words to rewrite; "status" is blocked only in its social
  sense ("social status", "high-status"), not in "status update".
- Buttons no longer fade their colours, so the accessibility scan never catches text mid-fade.

## 2026-12-12 — Hover effects
- Cards and blocks magnify slightly on hover or keyboard focus: boxed cards (home episodes,
  character matches, cast, lore, Wrapped facts, emoji tiles) grow and lift with a deeper shadow
  (`.pop`); plain tiles and rows (stat tiles, traits, observations, map items, roasts, group
  claims, people and chat lists, evidence) grow inside a parchment highlight (`.pop-soft`) without
  shifting the layout. Buttons grow a little too. No scaling under reduced-motion settings.

## 2026-12-12 — Pirate-adventure theme
- At the owner's request ("make it One Piece themed") the anime night theme became an original
  pirate-adventure look: bright sky and sea with a sun, drifting clouds, gulls, an island and a
  bobbing sailing ship, rolling waves along the bottom; parchment panels topped with a wooden
  plank; chunky manga lettering (Luckiest Guy) and typewriter labels (Special Elite); captain-red
  buttons and current tab; plaques hanging from a rope; "Six islands to explore". One Piece's own
  characters, logo and artwork are deliberately not used (copyright).
- Colours checked by the e2e accessibility scan: red and faint ink darkened to pass AA on parchment.

## 2026-12-12 — New name
- The product is now **S.E.E.N. — Summarising Everything Everyone Neglected** (was "Your Chat
  Universe"): site header, browser tab titles, API title, README and AGENTS. The released AI
  preamble `_preamble_v1.md` still says the old name (released prompts are immutable; users never
  see it). The repository is still called Chatter-Box.

## 2026-12-12 — Anime theme
- New look, at the owner's request, modelled on the game-UI feel of a Minecraft-themed event site
  but anime-themed: a night-sky backdrop (moon, mountains, torii gate, cherry branch, falling
  petals; original SVG, petals off under reduced motion), solid panels with a sakura-pink band and
  hard shadows, outlined title lettering (Dela Gothic One), pixel-style labels (DotGothic16),
  chunky 3D buttons, bordered status badges, chat sections as hanging plaques, home features as
  "episode" cards. Upload progress uses the pixel loading-bar style (it shows real bytes sent).
- Deliberately not copied: the reference's opening percentage loader, which would be simulated
  progress and would delay every page.
- Dark only (the old light/dark editorial palette is gone); print still renders black on white.

## 2026-12-12 — Less repetition
- A fictional character is matched to at most 2 people per chat, and an archetype can't reuse a
  word ("Coordinator", "Pragmatic", ...) already in 2 other people's archetypes. Both are enforced
  in Python (`app/pipeline/variety.py`) and stated in the new prompts `personality_v3` and
  `character_match_v3`. Measured before: one villain was given to 9 of the 12 people with matches.
- Profiles are shorter: the separate title, communication fingerprint, conversation habits,
  distinctive behaviours, topic behaviour, strengths and blind spots are gone; the narrative is
  1–2 paragraphs and traits 1–4. The full observation list is collapsed at the bottom.
- Lore no longer repeats the conversation map's overview; Wrapped shows a headline and one summary
  (not a third "highlight" sentence); the artwork/billing note appears once on the Universe page
  instead of under every character; the print control is a small button.
- Existing profiles and matches were made with the old prompts, so they show as "not started"
  and must be generated again (cache keys include the prompt version).
- Test fix: the "profile needs the map" test no longer races the background job runner.

## 2026-12-12 — Speed
- Production on this Mac now defaults to `gemini-3.1-flash-lite` (unless a model is set in
  `backend/.env`). On the free tier `gemini-3.5-flash` took 10–180 s per call, with timeouts,
  server errors and an exhausted daily quota; flash-lite answers in 1–9 s. Conversation map
  63 s → 9–13 s; a profile went from minutes to about 28 s. Trade-off: flash-lite more often
  fails validation on the first try (an automatic retry adds about 7 s), and analyses cached
  under the old model aren't shown after the switch (cache keys include the model).
- A profile's character matches and roasts now run concurrently (about 3–6 s saved). If one
  fails, the other is cancelled and the job reports the original error category.
- `deploy/mac/chat-universe.sh restart` restarts the app without restarting the tunnel, so a
  quick tunnel keeps its address.
- Measured page loads through Cloudflare: first visit 0.5–0.9 s, repeat visits 0.15–0.23 s;
  the server renders chat pages in under 13 ms.

## 2026-12-12 — Phase 12: Integration, security and production readiness
- Rate limiting: in-memory sliding windows per session and per IP for uploads (20/h) and AI
  requests (60/h), plus a per-IP request flood limit. Over the limit returns 429 with
  `Retry-After`. `TRUSTED_PROXY_HOPS` controls whether `X-Forwarded-For` is trusted (counted from
  the right).
- Security headers: CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`
  and COOP from Next.js; API responses are `Cache-Control: no-store`.
- Deletion: `secure_delete` pragma, FTS index optimize and WAL truncation after deletes;
  migration `0008` rebuilds the search index to purge older deleted text. A test scans every
  file in the data directory for leftover text after one, all, or expired deletion.
- Large exports: recurring-phrase detection is now linear (30k adversarial messages went from
  over 5 min to 2.7 s); bulk FTS indexing on upload (migration `0007` drops the per-row insert
  trigger); statistics are precomputed in the background after upload. Large chats get
  `202 {status: "computing"}` and the Statistics page polls.
- Fixes found in the live Gemini journey: the production webpack build had no Tailwind styles
  (added `postcss.config.mjs`); a universe failed entirely when one compatibility pairing lacked
  evidence (unsupported pairings are now left out and named in the UI); fast universe/tone
  changes could leave the page stuck on a stale reply; Wrapped labelled its chart with the
  current year instead of the recap's.
- Failure-injection tests for every AI error category; `docs/DEPLOYMENT.md` and
  `docs/COMPLETION_CRITERIA.md`.
- Verification: backend 202 passed / 12 live deselected, Ruff, format, strict mypy; frontend
  lint, typecheck, 28 unit tests, Webpack build, Playwright E2E. Live browser journey on real
  Gemini with fictional data only.

## 2026-12-12 — Phase 11: Frontend and UX completion
- Added a Playwright end-to-end journey against the real backend (upload, every chat tab, mobile
  layout, delete) with axe-core accessibility scans in light and dark mode and a keyboard check.
- Added a quote-free print/save-as-PDF view on map, profile, group, universe, Wrapped and Lore pages;
  message evidence and signature phrases are excluded from print.
- Added retry controls to group, pair, Lore and Wrapped error states; replaced nested `<main>`
  elements; raised `--ink-faint` contrast; updated outdated "coming later" copy.
- Fixed a dead button: Wrapped's refresh returned the cached recap unchanged. It is now "Rewrite
  narration" and sends `regenerate: true`; the job replaces the cached recap atomically, and a
  failed rewrite keeps the previous recap with a visible error.
- Mobile: the active chat tab scrolls into view; the Ask form puts the question box full width.
- Verification: backend 174 passed / 12 live deselected, Ruff, format, strict mypy; frontend lint,
  typecheck, 23 unit tests, Webpack production build, and 1 Playwright E2E pass.

## 2026-12-12 — Phase 10: Ask AI
- Added SQLite FTS5 message retrieval with synchronized indexing, participant filtering and nearby
  context; no embeddings dependency was needed.
- Added a consent-gated Ask AI API and chat UI. Gemini sees bounded retrieved evidence; Python
  validates citations and re-reads displayed evidence from the database.
- Verification: 173 backend tests, Ruff, format and strict mypy pass; synthetic live Gemini Ask
  check passes with `gemini-3.1-flash-lite`; frontend lint, typecheck and 22 tests pass.

## 2026-12-12 — Phase 8: Character visuals (implementation complete; live access blocked)
- Added original symbolic art specs and on-demand Gemini requests for cast posters and character
  portraits; visual generation uses a separate job and does not alter the text universe.
- Added safe image type/size validation, private UUID-based per-chat file storage, session-protected
  image delivery, cleanup on deletion/retention, and honest progress/retry/unavailable UI states.
- Added migration `0005` for image metadata. No participant names or chat quotes are sent in visual
  prompts.
- Verification: backend 167 passed / 10 live tests deselected; Ruff, format and strict mypy pass.
  Frontend lint, typecheck, 22 tests and Webpack build pass. Live synthetic image check was skipped
  because the current free-tier key cannot access the configured image model; no image was created.
  Phase 8 remains blocked on the account owner deciding whether to enable billing.

## 2026-12-12 — Phase 7: Fictional Universe Engine
- Added a selectable universe/tone flow with named custom universes; one comparative, background
  job creates the full cast, original season outline, episodes and compatibility set.
- Generation reuses the conversation map and group portrait, includes cached verified observations
  when available, validates complete cast assignments and citations, then runs a separate evidence
  QA pass. Results are cached per configuration and evidence is re-read for display.
- Added the Universe tab with progress/retry, evidence drawers, cast cards, season and compatibility.
- Verification: backend 163 passed offline, 9 live tests deselected; Ruff, format and strict mypy
  pass. Live synthetic chat: 1 passed using Gemini 3.1 Flash Lite; Anime and Sitcom outputs
  completed without rerunning map/group stages. Frontend lint, typecheck, 22 tests and Webpack
  production build pass. Turbopack's CSS worker cannot bind in this environment.

## 2026-12-12 — Phase 6 group analysis (verified)
- Added evidence-cited group portraits, computed reply adjacency, evidence-backed awards, and
  on-demand pair analysis behind consent and conversation-map prerequisites.
- Added a Group dashboard with group patterns, message evidence, reply connections, pair selection,
  and honest job states. Added a separate verdict-style QA pass, versioned prompt and artifact
  caching without a schema migration, and pronoun-safe v2 individual prompts.
- Optimized repeated analytics text processing with bounded per-calculation caches; the existing
  100k-message performance check passes without changing its threshold.
- Verification: backend 157 passed / 8 live tests deselected; Ruff, format and strict mypy pass.
  Frontend 22 tests, lint, typecheck and Webpack production build pass. Live Gemini group/pair test
  passed with `GEMINI_TEXT_MODEL=gemini-3.1-flash-lite` (1 passed in
  15.48s); stage 1, group analysis, claim QA and pair analysis all succeeded on the synthetic chat.
  Earlier attempt using Gemini 3.6 Flash hit its daily quota at the pair request.

All meaningful changes, newest first. Dates are absolute (YYYY-MM-DD).

## 2026-12-12 — Phase 5: Individual personality analysis
- People tab and per-person profiles: behaviour observations with evidence, QA pass (unsupported
  claims dropped, weak ones labelled), personality profile with Python-filled numbers, 5 fictional
  character matches from a curated catalogue, roasts with a safety blocklist + QA, roast level and
  "new roasts" rerun only the roast step. Endpoints under `/api/chats/{id}/people`.
- Prompts behaviour/behaviour_merge/claim_qa/personality/character_match/roasts v1 (pinned).
- Statistics `analytics_v2`: a message is a question when any sentence ends in "?" (was: only the
  last character). Profiles are stored with placeholders and filled on read.

## 2026-12-12 — Phase 4: Conversation intelligence and statistics
- Measured statistics (`app/analytics/`, version `analytics_v1`): totals, active days, streaks,
  conversations (60-min gap), per-person counts/words/media/emoji/questions/reply times, monthly,
  hourly and weekday activity, busiest day, longest conversation and silences, reply pairs, emoji,
  recurring and signature phrases. Cached per chat. `GET /api/chats/{id}/stats`.
- Stage 1 "conversation map" (AI): token-estimated chunking with overlap, per-part extraction,
  merge, every cited message/participant ID checked against the chat before saving, artifact cache
  (re-running costs nothing; a failed run re-uses finished parts). Prompts
  `conversation_intelligence_v1`, `conversation_merge_v1`.
- Persistent background jobs with real progress, including "rate limit reached, retrying in N s";
  jobs interrupted by a restart are marked failed. `GET /api/jobs/{id}`.
- Explicit AI consent before any chat is sent to Gemini, stored per chat; wording depends on the
  Gemini tier (free tier: Google may use the content). `/api/config` exposes `ai_tier`.
- Fix: Gemini rejects response schemas with many length limits ("too many states"); those limits
  are now enforced on our side only (`app/ai/schema.py`), with tests.
- Frontend: chat tabs (Overview, Statistics, Conversation map); accessible column/bar charts with
  table views; consent, progress, failure/retry and results views with expandable evidence.
- Migration `0004`: `analytics`, `artifacts`, `jobs`, `chats.ai_consent_at`, `ai_calls.job_id` FK.

## 2026-12-12 — Phase 3: Gemini integration
- `app/ai/`: `LLMProvider` protocol and `GeminiProvider` (official `google-genai` 3.9.0, async,
  JSON-schema structured output, Pydantic re-validation, one repair turn, English-only check,
  citation checks hook, retries with backoff + jitter honouring Google's retry delay, error
  categories incl. free-tier quota detection, timeouts). Chat data serialised as escaped JSON lines
  inside `<chat_data>`.
- Prompt registry (`app/prompts/`): shared preamble v1 (untrusted data, English, evidence, content
  rules) and `smoke_summary_v1`; released files pinned by SHA-256 and enforced by a test.
- `ai_calls` telemetry table (migration `0003`): counts, latency, status, category, cost (0 on free
  tier; unknown paid prices stay empty). No prompt or response text stored or logged.
- Settings for tier, API version, model IDs (chosen from live probes), timeouts, retries, prices.
- `python -m app.ai.check [--smoke]` verifies the key and configured models without printing it.
- Tests: 39 new offline tests with a labelled fake client; 5 live tests (`pytest -m live`).

## 2026-12-12 — Phase 2: WhatsApp parser and upload
- Parser (`backend/app/parsing/`, version `whatsapp_txt_v1`): Android and iOS headers; 12h/24h with
  `am`/`a.m.`/U+202F variants; `/ . -` separators; 2/4-digit years; ISO dates; whole-file DMY/MDY
  resolution by evidence then chronology (warns only when truly ambiguous); multiline messages;
  English-UI system events (never attributed to participants); iOS group-name notifications;
  media/deleted/edited/poll/location/contact/call kinds; BOM/UTF-16/CRLF; zip/binary/empty/
  non-WhatsApp rejection with user-safe messages; deterministic `m<n>` / `p<n>` IDs; group vs
  direct detection; group subject + title derivation.
- DB migration `0002`: `chats`, `participants`, `messages` (cascade from session).
- API: `POST /api/chats` (raw body, consent, 50 MB cap, `.txt` only), `GET /api/chats`,
  `GET /api/chats/{id}`, `GET /api/chats/{id}/messages`, `DELETE /api/chats/{id}`,
  `DELETE /api/me`, `GET /api/config`; expired chats hidden and purged by an hourly sweeper.
- Frontend: upload panel (drag/drop, consent, real byte progress, honest "reading" state,
  errors), "Your chats" list with delete-all, chat page (participants, what was read, parse
  notes, message browser with per-person filter, delete). Native `<dialog>` confirmations.
- Fixes found in testing: Next.js proxy buffered request bodies only up to 10 MB, stalling larger
  uploads (set `experimental.proxyClientMaxBodySize: "64mb"`); Devanagari initials were split on
  combining marks (now grapheme-aware); spurious date-ambiguity warning when day == month.
- Removed unused `python-multipart` dependency.
- Verified against the owner's real iPhone export (aggregate checks only). Fixed: invisible
  direction marks left in iOS poll options; captioned media (`caption ‎image omitted`) classified as
  text. New fixture `ios_polls_captions_pins.txt` reproduces the structure with fictional content.

## 2026-12-12 — Phase 1: Project foundation
- Backend (`backend/`): FastAPI app factory; pydantic-settings config with production validation
  (requires Gemini key + secure cookies; errors never print values); JSON logging with request IDs
  and a no-content policy; pure-ASGI request middleware that returns safe 500s with the request ID;
  safe error envelope (validation errors don't echo input); SQLAlchemy 2 + SQLite (WAL, FKs) +
  Alembic (`0001` sessions table, auto-migrate on startup); anonymous session cookie with hashed
  token; `GET /api/health`, `GET /api/session`; pytest/Ruff/mypy-strict configured; `.env.example`.
- Frontend (`frontend/`): Next.js 16.5 + React 19 + TS strict + Tailwind v4; design tokens
  (paper/ink palette, single accent, light + dark, Fraunces/Geist type); header/footer; honest
  landing page ("uploads not open yet"); live System Status panel from the real health endpoint
  with retry; `/api/*` proxy to backend; Vitest + Testing Library; `@types/node` raised to ^24 and
  `engines.node >=24` (template's ^20 conflicted with Vitest).
- Fix during phase: unexpected exceptions were logged without the request ID because Starlette's
  outer error middleware runs after ours; now handled inside our middleware, and the request ID is
  captured at log-record creation.
- Root `.gitignore` extended (Python, `data/`, DB files, `private_samples/`, WhatsApp exports,
  env/key files). Local `.claude/launch.json` (gitignored, absolute paths) for the desktop preview pane.

## 2026-12-12 — Phase 0: Repository inspection and architecture
- Inspected repository (initial commit only: LICENSE, README stub, .gitignore, .gitattributes) and
  local environment (Python 3.15.2, Node 26.15, SQLite 3.51; no Docker/Postgres/Redis).
- Chose architecture: FastAPI + SQLite/SQLAlchemy + in-process job runner backend; Next.js +
  TypeScript + Tailwind frontend; Gemini via `google-genai` behind a provider interface.
- Added persistent project docs: `AGENTS.md`, `CLAUDE.md`, `goal.md`, `memory.md`, `plan.md`,
  `CHANGELOG.md`, and `docs/` (architecture, AI pipeline, security & privacy, database schema,
  API specification, testing, external dependencies).
- Rewrote `README.md` to reflect actual (documentation-only) status. Existing MIT `LICENSE` kept.

## 2026-12-12 — Phase 9: Chat Wrapped and Lore
- Added year-scoped group and individual Wrapped jobs, with deterministic Python analytics for every
  displayed figure and concise Gemini narration. Recaps are cached by year, scope, analytics/prompt/
  schema version and model; years with no participant messages return an explicit failure.
- Added Wrapped and Lore chat tabs. Lore presents map topics, running jokes, references, nicknames,
  traditions, group habits, incidents and periods, each with the stored message evidence.
- Verification: 169 backend tests pass (11 live deselected), Ruff/format/strict mypy pass; frontend
  lint/typecheck, 22 tests and Webpack build pass. One synthetic live recap passes on
  `gemini-3.1-flash-lite` (571 input and 45 output tokens). Phase 8 image access remains blocked on
  the chosen free tier.
