# Testing Strategy

Status: tooling **installed and running (Phases 1–3)**: pytest 9.2 + httpx TestClient, Ruff 0.17,
mypy 2.4 (strict), Vitest 5.1 + Testing Library + jsdom, ESLint 10 (next config), tsc.
Backend tests use an isolated temp SQLite DB per test and never read `backend/.env`.
Phase 1 results: backend 15 passed; frontend 3 passed.
Phase 2 results: backend 66 passed (36 parser, 14 chat API, 16 system/config); frontend 11 passed.
Phase 3 results: backend 105 passed offline (20 provider with a labelled fake client, 19 support:
language, serialiser, registry lock, pricing, telemetry); live `pytest -m live`: 5 passed against
real Gemini (free tier). Live tests are deselected by default (`addopts -m 'not live'`) to save
quota; if no key is configured they skip and must be reported as NOT RUN.
Phase 4 results: backend 128 passed offline (analytics 7 incl. 100k-message performance, chunking
5, analysis API 9 with a labelled fake provider, schema-limit tests 2); live: 6 passed (adds the
end-to-end conversation map on a fictional multi-part chat). Frontend 18 passed (chart scale, map
consent/progress/failure/results).
Phase 5 results: backend 146 passed offline (profile checks 11: observation/QA/frequency/match/
roast/safety/placeholder/config-hash rules; people API 7 with a labelled task-dispatching fake
provider: eligibility, map required, full run with QA drops and Python-filled numbers, roast-level
and regeneration rerun only roasts, invented numbers fail and resume, forbidden-topic roasts fail,
privacy); live: 7 passed (adds the full profile on the fictional chat). Frontend 22 passed.
Phase 6 verification: backend Ruff, format and mypy pass; 157 backend tests pass, including group
and pair API flows with the labelled fake provider and claim-verdict filtering. The 100k-message
analytics test passes in 8.76s after bounded per-calculation text-metric caches (cache lifetime is
one calculation). The first live Phase 6 attempt reached Gemini: stage 1, group analysis and claim
QA succeeded, then pair analysis returned HTTP 429. Retrying with
`GEMINI_TEXT_MODEL=gemini-3.1-flash-lite` passed the complete group/pair test (1 passed in 15.48s),
including citation validation. Seven other live tests were deselected. Frontend lint,
typecheck, 22 tests and production build pass (build used
`next build --webpack`; Turbopack cannot start its CSS worker in this environment).
Real-export check: owner sample in `private_samples/` parsed and uploaded end to end; only
aggregates inspected (counts, kinds, masked line shapes).

Phase 7 verification: backend 163 passed offline, 9 live tests deselected; Ruff, format and strict
mypy pass. The gated real-Gemini test passed (1 passed) on a synthetic 12-message group using
`GEMINI_TEXT_MODEL=gemini-3.1-flash-lite`: Anime and Sitcom universes both completed, and telemetry
assertions confirmed the map/group stages were not called again. Frontend lint, typecheck and 22
tests pass; Webpack production build passes. Turbopack still cannot bind its CSS worker here.

Phase 8 implementation verification: backend 167 passed offline, 10 live tests deselected; Ruff,
format and strict mypy pass. Storage/API tests cover on-demand fake-provider output (test double
only), session-checked delivery, MIME/path validation and deletion cleanup. Frontend lint,
typecheck, 22 tests and `next build --webpack` pass. The one live image test used only a synthetic
prompt but was skipped because the configured Gemini image model is unavailable to the current
free-tier key. No generated image was produced; image acceptance remains blocked until owner-side
model access is enabled and live generation plus display can be verified.

Phase 9 verification: `tests/integration/test_wrapped_api.py` checks group and individual annual
facts, narration, and Lore message evidence using a labelled fake provider. Wrapped numbers are
computed through the deterministic analytics functions, not supplied by the test model. The live
synthetic check `tests/live/test_wrapped_live.py` passed with `gemini-3.1-flash-lite` (1 request,
571 input and 45 output tokens); no real export was used.

Phase 10 verification: four Ask integration tests cover consent, bounded retrieval/context,
no-match behavior, invalid model citations, Unicode/operator-safe FTS terms, and index maintenance.
All 173 offline backend tests pass; Ruff, formatting and strict mypy pass. The live synthetic Ask
test passed with `gemini-3.1-flash-lite` (one request; 753 input and 40 output tokens) with valid
citations. Frontend lint, typecheck and 22 Vitest tests pass.

Phase 12 verification: backend 202 passed / 12 live deselected (rate limits, security headers,
failure injection for every AI error category, on-disk deletion scans, background statistics,
FTS index tracking, universe pairing omission); Ruff, format and strict mypy pass. Frontend lint,
typecheck, 28 Vitest tests (including stale-reply and Wrapped year regressions), Webpack build and
the Playwright E2E (now also asserting no CSP violations or page errors and that Tailwind styles
apply) pass. Manual live journey on the production build with real Gemini and a fictional chat:
map, group, profile, universe, Wrapped and its rewrite, Lore, Ask, Statistics, delete. Large-export
load test with a 48 MB synthetic export through the production proxy. Gap: the E2E runs on
`next dev`, so it does not cover the webpack production CSS pipeline.

## Layers

| Layer | Tooling | Scope |
|---|---|---|
| Parser unit tests | pytest | Every supported format, locale, multiline, system events, attachments, deleted, edited, unusual names, BOM/encodings, empty/malformed, Hindi/Hinglish/emoji content, large synthetic file (performance bound). |
| Analytics unit tests | pytest | Exact expected counts from small hand-built fixtures. |
| Schema/validation tests | pytest | Pydantic models, message-ID validator, statistic checker, English-only checker, safety filter. |
| AI provider tests | pytest with a **test-only fake provider** (in `tests/`, never importable by app code paths in production) | Retry, timeout, invalid JSON repair, error categories. |
| Live Gemini tests | pytest marker `live` (skipped unless `GEMINI_API_KEY` set; reported as **not run**, never as passed) | Real structured call per stage on a small synthetic fixture. |
| API tests | pytest + httpx `AsyncClient` | Upload, isolation between sessions, deletion cascade, errors. |
| Frontend unit | Vitest + Testing Library | Components, states. |
| E2E | Playwright (`frontend/e2e/`, `npm run test:e2e`) | Phase 11: upload → every chat tab → mobile (no horizontal overflow, active tab in view) → delete, against a real backend started by the config with AI disabled; axe-core scans each page (light + dark on home) and keyboard skip-link focus is checked. AI-generated flows with live Gemini: Phase 12. |
| Static | Ruff, mypy (strict on app), ESLint, `tsc --noEmit`, `next build` | Every phase. |

## Fixtures

- `backend/tests/fixtures/` contains **synthetic** chats written for testing (fictional names),
  clearly labelled. **Never commit real private exports.** Real exports for manual testing go in
  `private_samples/` (gitignored).

## Rules

Never delete, skip or weaken a failing test to get green; fix the code or document why the
expectation was wrong. Never report live-API tests as passing when they were skipped.
