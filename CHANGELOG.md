# Changelog

All meaningful changes, newest first. Dates are absolute (YYYY-MM-DD).

## 2026-12-12 — Phase 0: Repository inspection and architecture
- Inspected repository (initial commit only: LICENSE, README stub, .gitignore, .gitattributes) and
  local environment (Python 3.15.2, Node 26.15, SQLite 3.51; no Docker/Postgres/Redis).
- Chose architecture: FastAPI + SQLite/SQLAlchemy + in-process job runner backend; Next.js +
  TypeScript + Tailwind frontend; Gemini via `google-genai` behind a provider interface.
- Added persistent project docs: `AGENTS.md`, `CLAUDE.md`, `goal.md`, `memory.md`, `plan.md`,
  `CHANGELOG.md`, and `docs/` (architecture, AI pipeline, security & privacy, database schema,
  API specification, testing, external dependencies).
- Rewrote `README.md` to reflect actual (documentation-only) status. Existing MIT `LICENSE` kept.
