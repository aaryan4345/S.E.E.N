# API Specification

Status: `/api/health` and `/api/session` **implemented (Phase 1)**; the rest are planned. Endpoints are marked with the phase that implements them; update
this file as each lands. All routes are under `/api`, JSON unless noted, scoped to the caller's
session cookie. Errors: `{"error": {"category": "...", "message": "safe text", "request_id": "..."}}`.

| Method & path | Purpose | Phase |
|---|---|---|
| `GET /api/health` | **Implemented.** `{status, version, environment, database, ai_configured}`; 200, or 503 with `status: "degraded"` when the DB is unreachable. Never includes the key. | 1 |
| `GET /api/session` | **Implemented.** Creates the anonymous session cookie (`cu_session`, HttpOnly, SameSite=Lax, Secure in prod) if missing/unknown; returns `{active, created_at}`. | 1 |
| `POST /api/chats` | Multipart upload (`file`, `consent=true`) → parse → chat summary | 2 |
| `GET /api/chats` | List my chats | 2 |
| `GET /api/chats/{chat_id}` | Summary: type, participants, date range, counts, parse warnings | 2 |
| `GET /api/chats/{chat_id}/messages?cursor&limit&participant` | Paged messages (for evidence views) | 2 |
| `GET /api/chats/{chat_id}/messages/{local_id}` | One message + context window | 2/4 |
| `DELETE /api/chats/{chat_id}` | Delete chat and everything derived | 2 |
| `DELETE /api/me` | Delete all my data | 2 |
| `GET /api/chats/{chat_id}/analytics` | Deterministic statistics | 4 |
| `POST /api/chats/{chat_id}/intelligence` | Start/return stage-1 job | 4 |
| `GET /api/jobs/{job_id}` | Job status and real progress | 4 |
| `POST /api/chats/{chat_id}/participants/{pid}/profile` | Behaviour + personality (config body) | 5 |
| `POST /api/chats/{chat_id}/participants/{pid}/roasts` | (Re)generate roasts only | 5 |
| `POST /api/chats/{chat_id}/participants/{pid}/character-matches` | Character matching | 5 |
| `POST /api/chats/{chat_id}/group` | Group profile + awards | 6 |
| `POST /api/chats/{chat_id}/pairs` | Pair analysis for requested pairs | 6 |
| `POST /api/chats/{chat_id}/universes` | Cast for `{universe, tone, custom_prompt?}` | 7 |
| `POST /api/chats/{chat_id}/universes/{uid}/storyline` | Season + episodes | 7 |
| `POST /api/chats/{chat_id}/universes/{uid}/compatibility` | Duos/teams | 7 |
| `POST /api/chats/{chat_id}/universes/{uid}/images` | Portraits/poster/covers | 8 |
| `GET /api/images/{image_id}` | Authenticated image bytes | 8 |
| `POST /api/chats/{chat_id}/wrapped` | Group or `participant_id` Wrapped | 9 |
| `POST /api/chats/{chat_id}/lore` | Lore archive | 9 |
| `POST /api/chats/{chat_id}/ask` | Grounded Q&A with evidence | 10 |
| `GET /api/artifacts/{artifact_id}` | Fetch any generated artifact | 4+ |
