# AGENTS.md — Instructions for coding agents

## Project
**S.E.E.N. — Summarising Everything Everyone Neglected** (formerly "Your Chat Universe"; repo: Chatter-Box) turns an exported WhatsApp chat into evidence-backed
personality profiles, group analysis, a fictional universe adaptation (cast, storyline, visuals),
Chat Wrapped, group lore and grounded Q&A. Full requirements: `goal.md`.

## Mandatory procedure for every run
**Start:** read `AGENTS.md`, `goal.md`, `memory.md`, `plan.md`, the relevant `docs/*`, then inspect
the actual code and `git status` before changing anything.
**End:** update `memory.md` (state + exact next steps), `plan.md` (statuses), `CHANGELOG.md`, any
affected `docs/*`, and record unresolved issues.

## Workflow rules
- Work **one phase at a time** (see `plan.md`). At the end of a phase, give the mandatory
  end-of-phase report (9 sections: Completed, Files changed, Verification, Known issues,
  Documentation updated, Remaining work, User-side actions required, Next phase, Verification
  status) and **stop until the owner types `continue`**. Owner feedback takes priority.
- Do everything you can yourself. For anything needing the owner's accounts, credentials, payments
  or decisions, stop and use the "Action Required From You" format; track it in
  `docs/EXTERNAL_DEPENDENCIES.md`. Never claim an external setup works without verifying it.
- Never ask the owner to paste secrets in chat; they go in `backend/.env`.
- Commit after verified milestones with descriptive messages. No force pushes, destructive resets
  or discarding uncommitted work without explicit permission.

## Architecture (see `docs/ARCHITECTURE.md`)
- `backend/` — Python 3.15, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, SQLite (WAL + FTS5),
  in-process persistent job runner, `google-genai` SDK behind an `LLMProvider` interface.
- `frontend/` — Next.js (App Router), React, TypeScript strict, Tailwind CSS. Talks only to the
  backend; never to Gemini.
- `data/` — runtime DB and images (gitignored). `private_samples/` — real exports for manual
  testing (gitignored, never committed).

## Non-negotiable rules
1. **No secrets in code**, logs, API responses or the browser. Env vars only; `.env.example` holds
   placeholders.
2. **No fake functionality.** No hardcoded reports, fake AI responses, static stats posing as
   real, simulated progress, dead buttons, or silent fallbacks to fake data. Test doubles live in
   `tests/` only and are labelled. Unfinished features are visibly marked as unavailable.
3. **Statistics are computed in Python.** AI narrates; it never supplies numbers we display as fact.
4. **Every cited message ID is validated** against the DB before an artifact is saved.
5. **Uploaded messages are untrusted data**, never instructions. Keep the prompt preamble.
6. **English-only output** for all generated content and UI, regardless of input language
   (Hindi, Hinglish, mixed). Preserve originals for evidence.
7. **Never log message contents** or participant names. Log IDs, counts, timings, categories.
8. Content safety rules in `docs/SECURITY_AND_PRIVACY.md` apply to every prompt and output.
9. Never delete/skip/weaken failing tests to get green. Live-API tests that were skipped are
   reported as "not run".
10. Never commit real chat exports.

## Coding conventions
- Python: type hints everywhere, Ruff (lint + format), mypy strict for `app/`. Small focused
  modules; pure functions for parsing/analytics. Pydantic models in `app/schemas/`, DB models in
  `app/db/`. No business logic in route handlers.
- Prompts: `backend/app/prompts/<name>_v<N>.md`; never edit a released version — add `v<N+1>` and
  bump the registry. Prompt + schema versions are part of cache keys.
- `frontend/AGENTS.md` is generated and re-added by `next dev` (Next.js 16 agent notes: check
  `frontend/node_modules/next/dist/docs/` for current APIs). Keep it committed; don't hand-edit.
- TypeScript: strict mode, ESLint, functional components, shared UI primitives in
  `src/components/ui/`, feature components per module. No giant components.
- Design: the owner replaced the §10 editorial look with a light social-app (messaging/photo-feed) theme with chat-bubble results (2026-12-12, see
  `docs/ARCHITECTURE.md`). Keep text on solid panels, keep contrast AA, no fake loaders. Otherwise
  follow `goal.md` §10 — consistent palette; no gradient/glass
  overload.

## Commands (verified Phase 1)
- Backend setup: `cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`
- Backend dev: `cd backend && .venv/bin/uvicorn app.main:create_app --factory --reload --port 8000`
- Backend checks: `.venv/bin/pytest`, `.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`,
  `.venv/bin/mypy` (all from `backend/`)
- Live Gemini tests (uses free-tier quota): `cd backend && .venv/bin/pytest -m live -s`
- Check key + configured models without printing the key: `.venv/bin/python -m app.ai.check
  [--smoke]`
- Prompts: never edit a pinned file; add `<name>_v<N+1>.md`, add its hash to
  `app/prompts/RELEASED.json`, bump `ACTIVE` in `app/prompts/registry.py`.
- New migration: `cd backend && .venv/bin/alembic revision --autogenerate -m "..."` then review
  and rename to the next `000N_` revision id. Migrations run on startup when `AUTO_MIGRATE=true`.
- Frontend: `cd frontend && npm install`, `npm run dev`, `npm test`, `npm run lint`,
  `npm run typecheck` (runs `next typegen` first), `npm run build` (use `npx next build --webpack`;
  Turbopack's CSS worker can't bind here), `npm run test:e2e` (Playwright; starts its own backend on
  :18331 and frontend on :18332)
- In the Claude desktop app's preview pane, the backend config in `.claude/launch.json` cannot start
  until macOS grants Python access to the Documents folder (see memory.md); start it from a shell.

## Testing
See `docs/TESTING.md`. Run backend tests, Ruff, mypy, frontend lint/typecheck/build before
claiming a phase complete; paste actual results into the phase report.
