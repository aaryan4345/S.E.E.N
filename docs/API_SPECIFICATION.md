# API Specification

Status: system, chat, statistics, stage-1 and job endpoints **implemented (Phases 1–4)**; the rest are planned. Endpoints are marked with the phase that implements them; update
this file as each lands. All routes are under `/api`, JSON unless noted, scoped to the caller's
session cookie. Errors: `{"error": {"category": "...", "message": "safe text", "request_id": "..."}}`.

| Method & path | Purpose | Phase |
|---|---|---|
| `GET /api/health` | **Implemented.** `{status, version, environment, database, ai_configured}`; 200, or 503 with `status: "degraded"` when the DB is unreachable. Never includes the key. | 1 |
| `GET /api/session` | **Implemented.** Creates the anonymous session cookie (`cu_session`, HttpOnly, SameSite=Lax, Secure in prod) if missing/unknown; returns `{active, created_at}`. | 1 |
| `GET /api/config` | **Implemented.** `{max_upload_mb, data_retention_days, ai_configured, ai_tier}` (`free`/`paid`, drives consent wording; no secrets). | 2, 4 |
| `POST /api/chats?consent=true` | **Implemented.** Raw `.txt` bytes as the body (`Content-Type: text/plain`), optional URL-encoded `X-File-Name`. 400 `consent_required`, 413 `payload_too_large`, 415/422 `unsupported_file` (zip, binary, empty, not WhatsApp, wrong extension). 201 → `ChatDetail`. | 2 |
| `GET /api/chats` | **Implemented.** `{items: ChatSummary[]}` newest first, excluding expired. | 2 |
| `GET /api/chats/{chat_id}` | **Implemented.** `ChatDetail`: summary + `participants[{id:"p1",display_name,message_count}]`, `warnings[{code,message,count}]`, `kind_counts`. 404 if not owned/expired. | 2 |
| `GET /api/chats/{chat_id}/messages?after=-1&limit=100&participant=p2` | **Implemented.** Ordinal-cursor paging; `{items:[{id:"m12",sent_at,participant_id,kind,text,is_edited}], next_after}`. `sent_at` is naive exporter-local time. | 2 |
| `GET /api/chats/{chat_id}/messages/{local_id}` | One message + context window | 4 |
| `DELETE /api/chats/{chat_id}` | **Implemented.** 204; cascades participants/messages (and future artifacts). | 2 |
| `DELETE /api/me` | **Implemented.** 204; deletes session + all chats; clears cookie. | 2 |
| `GET /api/chats/{chat_id}/stats` | **Implemented.** `ChatAnalytics` (measured, no AI; cached per `analytics_v1`). See `app/analytics/models.py`. | 4 |
| `GET /api/chats/{chat_id}/intelligence` | **Implemented.** `{status: not_started/queued/running/failed/ready, ai_available, ai_consent_at, job, result}`; `result.evidence` maps every cited ID to the message re-read from the DB. | 4 |
| `POST /api/chats/{chat_id}/intelligence` | **Implemented.** Body `{consent: bool}`. 503 `ai_unavailable` without a key; 400 `consent_required` unless consent is given now or was stored. 202 when a job was queued, 200 when a result or active job already exists (no duplicate calls). | 4 |
| `GET /api/jobs/{job_id}` | **Implemented.** `{id, kind, status, progress_done, progress_total, step_label, error_category, error_message, timestamps}`; 404 unless the job's chat belongs to the caller. | 4 |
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
