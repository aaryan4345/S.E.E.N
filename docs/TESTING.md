# Testing Strategy

Status: **strategy (Phase 0).** Tooling installed in Phase 1. Record real commands and results in
each phase report and `memory.md`.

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
| E2E | Playwright (Phase 11/12) | Upload → participants → report → universe → wrapped → ask, against the real backend. |
| Static | Ruff, mypy (strict on app), ESLint, `tsc --noEmit`, `next build` | Every phase. |

## Fixtures

- `backend/tests/fixtures/` contains **synthetic** chats written for testing (fictional names),
  clearly labelled. **Never commit real private exports.** Real exports for manual testing go in
  `private_samples/` (gitignored).

## Rules

Never delete, skip or weaken a failing test to get green; fix the code or document why the
expectation was wrong. Never report live-API tests as passing when they were skipped.
