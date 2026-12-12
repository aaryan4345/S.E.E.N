# memory.md — Persistent Development Context

_Last updated: 2026-12-12, end of Phase 1._

## Current state
- **Phase 0 COMPLETED, Phase 1 COMPLETED.** Next: **Phase 2 — WhatsApp parser + upload**
  (awaiting owner's `continue`).
- Work happens on local branch **`develop`** (created Phase 0; `main` untouched). Nothing pushed.
- Running app: backend serves `/api/health` and `/api/session`; frontend shows a landing page that
  honestly says uploads aren't open, plus a live System Status panel. **No analysis features yet.**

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
- `GEMINI_API_KEY` not configured yet.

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
- Gemini API key (needed to verify Phase 3) and free vs paid tier (privacy). Guide in
  `docs/EXTERNAL_DEPENDENCIES.md`.
- Deployment target (Phase 12).

## Known problems / tech debt
- Starlette warns that using `httpx` with its TestClient is deprecated (suggests `httpx2`). Harmless
  for now; revisit when changing test client deps (verify the package first).
- Upload bodies through the Next.js rewrite proxy may hit a default body-size limit — check and
  configure in Phase 2 before relying on 50 MB uploads.
- `next build` prerenders `/` statically; fine now, revisit when pages need per-session data.

## Commands
See `AGENTS.md` → Commands (all verified in Phase 1).

## Exact next steps (Phase 2)
1. Write ≥ 15 synthetic WhatsApp fixtures (Android/iOS, 12h/24h, DMY/MDY, NBSP/LRM, multiline,
   system events, media/deleted/edited, odd names, Hindi/Hinglish/emoji, BOM/UTF-16, empty/garbage).
2. Implement `app/parsing/` (pure functions: format detection → line tokenizer → message assembly
   → system-event classification → participant/ID assignment → chat-type detection → warnings).
3. Migration `0002`: chats, participants, messages (+ FTS5 virtual table + triggers).
4. Upload endpoint with consent, size/encoding/content validation (check Next proxy body limit);
   list/get/messages/delete chat; `DELETE /api/me`; retention sweeper.
5. Frontend: consent + upload flow, participants screen, delete controls.
6. Ask owner for a real export placed in `private_samples/` for manual verification.
