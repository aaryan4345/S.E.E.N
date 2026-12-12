# Changelog

All meaningful changes, newest first. Dates are absolute (YYYY-MM-DD).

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
