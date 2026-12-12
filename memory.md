# memory.md — Persistent Development Context

_Last updated: 2026-12-12, end of Phase 0._

## Current state
- **Phase 0 COMPLETED.** Only documentation exists; **no application code yet.**
- Next: **Phase 1 — Project foundation** (awaiting owner's `continue`).

## Repository facts (verified 2026-12-12)
- Remote: `origin` → github.com/aaryan4345/Chatter-Box, branch `main`.
- Pre-existing files (kept): `LICENSE` (MIT, © 2026 Aaryan Gupta — correct, unchanged),
  `.gitattributes` (`* text=auto`), `.gitignore` (GitHub Node template — Python/data entries still
  to be added in Phase 1), `README.md` (was a one-line stub; rewritten in Phase 0).

## Environment (verified 2026-12-12)
- macOS 26.5.2, Apple Silicon (arm64), 16 GB RAM.
- Python **3.15.2** (python.org framework build) + pip 26.2.2. No `uv`, `poetry`.
  Wheels confirmed available for cp315 arm64: pydantic-core 2.50.5, sqlalchemy 2.1.10;
  pure wheels: google-genai 3.9.0, fastapi 0.168.0, uvicorn 0.56.0.
- Node **26.15.0**, npm 11.21.3. No pnpm/yarn/bun. Latest `next` on npm: 16.5.1.
- SQLite 3.51.0 CLI. **No Docker, Postgres, Redis, Homebrew, gh.**
- `GEMINI_API_KEY` / `GOOGLE_API_KEY` not set in environment.

## Architectural decisions (rationale in docs/ARCHITECTURE.md)
1. Monorepo: `backend/` (FastAPI) + `frontend/` (Next.js). No microservices.
2. SQLite (WAL, FTS5) via SQLAlchemy 2 + Alembic; Postgres-compatible schema except FTS.
3. Background jobs: persisted `jobs` table + in-process asyncio worker (no Redis available).
4. Anonymous browser sessions (hashed cookie token) for access isolation; no accounts initially.
5. Raw upload bytes never stored; only parsed messages. Default retention 7 days (configurable).
6. Stable IDs: participants `p<n>` by first appearance; messages `m<ordinal>`; DB UUIDs for chats.
7. Gemini via `google-genai` behind `LLMProvider`; model IDs from env, confirmed via `models.list`
   in Phase 3 (not guessed).
8. Prompts versioned as files; prompt+schema version+model+config hash form cache keys.
9. Ask AI retrieval: SQLite FTS5 first, embeddings only if needed.
10. Character matching restricted to a curated catalogue of existing characters (IDs validated).

## Open decisions / owner input pending
- Gemini API key (needed to verify Phase 3). Guide in `docs/EXTERNAL_DEPENDENCIES.md`.
- Gemini free vs paid tier (privacy: free-tier content may be used by Google to improve products).
- Deployment target (Phase 12).

## Known problems
- None yet. Risk: Python 3.15 is very new; some less common packages may lack cp315 wheels —
  check before adding any dependency with compiled extensions.

## Commands
Not yet available (no code). Phase 1 will define: backend venv setup, run dev server, tests, lint;
frontend install, dev, lint, typecheck, build.

## Exact next steps (Phase 1)
1. Extend `.gitignore` (Python, `.venv`, `data/`, `private_samples/`, `*.db`, `backend/.env`).
2. Create `backend/` with pyproject, settings, logging, error handling, DB + Alembic, session
   middleware, `/api/health`, pytest/Ruff/mypy.
3. Create `frontend/` with Next.js 16 + TS + Tailwind + ESLint, design tokens, dev proxy, home
   page reading real health.
4. Verify all acceptance criteria in `plan.md` Phase 1; update docs; commit; report; stop.
