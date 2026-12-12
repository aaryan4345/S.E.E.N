# API Specification

Status: system, chat, statistics, stage-1, job, people/profile, group, pair, fictional-universe, visual, Wrapped, Lore and Ask AI endpoints **implemented (Phases 1–10; live image access blocked by the current key tier)**; the rest are planned. Endpoints are marked with the phase that implements them; update
this file as each lands. All routes are under `/api`, JSON unless noted, scoped to the caller's
session cookie. Errors: `{"error": {"category": "...", "message": "safe text", "request_id": "..."}}`.

Rate limits (Phase 12): `429` with category `rate_limited`, a `Retry-After` header and
`details: {retry_after_s, limit}`. Limited: uploads (`POST /api/chats`), AI starts (map, profile,
roasts, group, pair, universe, visuals, Wrapped, Ask) and a per-IP request flood limit.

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
| `GET /api/chats/{chat_id}/stats` | **Implemented.** `ChatAnalytics` (measured, no AI; cached per `analytics_v1`). See `app/analytics/models.py`. Statistics are precomputed after upload; for chats over 20,000 messages that are not ready yet the response is `202 {"status":"computing","message_count":n}` and the client polls. | 4, 12 |
| `GET /api/chats/{chat_id}/intelligence` | **Implemented.** `{status: not_started/queued/running/failed/ready, ai_available, ai_consent_at, job, result}`; `result.evidence` maps every cited ID to the message re-read from the DB. | 4 |
| `POST /api/chats/{chat_id}/intelligence` | **Implemented.** Body `{consent: bool}`. 503 `ai_unavailable` without a key; 400 `consent_required` unless consent is given now or was stored. 202 when a job was queued, 200 when a result or active job already exists (no duplicate calls). | 4 |
| `GET /api/jobs/{job_id}` | **Implemented.** `{id, kind, status, progress_done, progress_total, step_label, error_category, error_message, timestamps}`; 404 unless the job's chat belongs to the caller. | 4 |
| `GET /api/chats/{chat_id}/people` | **Implemented.** `{map_ready, ai_available, ai_consent_at, min_text_messages, people[{id, display_name, message_count, text_messages, eligible, status, job}]}`; status refers to the default config. | 5 |
| `GET /api/chats/{chat_id}/people/{pid}?tone&depth&roast&character_matching` | **Implemented.** `ProfileState`: eligibility (`unavailable_reason`), status/job, `measured` stats, verified `observations` (with verdict), `observations_dropped`, `frequency_adjustments`, `profile`, `matches` (with catalogue character), `roasts {items, variant, dropped}` (latest variant at that config), `evidence` (every cited message re-read from the DB). 404 for unknown person. | 5 |
| `POST /api/chats/{chat_id}/people/{pid}/profile` | **Implemented.** Body `{config}`. Runs observations → QA → profile → matches → roasts, reusing every cached step. 503 `ai_unavailable`, 400 `consent_required`, 422 `insufficient_data`, 409 `map_required`; 202 when queued, 200 when ready or already running. | 5 |
| `POST /api/chats/{chat_id}/people/{pid}/roasts` | **Implemented.** Body `{config}`. A new roast variant only (409 `map_required`/no profile yet). | 5 |
| `GET /api/chats/{chat_id}/group` | **Implemented.** Group job status and cached portrait with computed reply adjacency and re-read evidence. | 6 |
| `POST /api/chats/{chat_id}/group` | **Implemented.** Queue group profile, roles, collective humour, dynamics and evidence-backed awards. Requires consent and stage-1 map. | 6 |
| `GET /api/chats/{chat_id}/pairs?participant_a=p1&participant_b=p2` | **Implemented.** Pair job status and cached result with re-read evidence. | 6 |
| `POST /api/chats/{chat_id}/pairs` | **Implemented.** Body `{participant_a,participant_b}`; queue on-demand pair analysis. Requires consent and stage-1 map. | 6 |
| `GET /api/chats/{chat_id}/universe?kind&tone&custom_name` | **Implemented.** Returns the selected configuration's job state or cached validated result, including cast, fictional season, compatibility and re-read message evidence. Compatibility pairings that fail evidence review are left out (0–7 kept); the UI names the missing kinds. | 7 |
| `POST /api/chats/{chat_id}/universe` | **Implemented.** Body `{config:{kind,tone,custom_name}}`; one comparative job creates cast, story and compatibility together. Requires consent, the conversation map and group portrait. Supports preset genres (`anime`, `superhero`, `sitcom`, `fantasy_kingdom`, `horror_movie`, `school_drama`) or a named custom setting. Each configuration is cached separately; every assignment is complete and every citation is checked before save. | 7 |
| `GET /api/chats/{chat_id}/visuals?subject=poster&kind&tone&custom_name` | **Implemented.** Returns image job state, visual specification and an authenticated image URL when ready. Subject is `poster` or a participant id such as `p2`. | 8 |
| `POST /api/chats/{chat_id}/visuals` | **Implemented.** Body `{config:{kind,tone,custom_name},subject}`; queues one requested poster or character portrait. Requires consent and an existing universe. A separate job failure leaves the text universe intact. | 8 |
| `GET /api/chats/{chat_id}/images/{image_id}` | **Implemented.** Session-protected image bytes with private/no-store caching; returns 404 for another session. | 8 |
| `GET /api/chats/{chat_id}/wrapped?year=2024&participant_id=p2` | Cached annual recap state, deterministic facts and AI narration; participant is optional (whole group by default). | 9 |
| `POST /api/chats/{chat_id}/wrapped` | Body `{year,participant_id?,regenerate?}`; queues a group or individual annual recap. A ready recap is returned as-is unless `regenerate` is true, which rewrites the narration and replaces the cached recap when the job succeeds (a failed rewrite keeps the old recap; the job error is returned). Requires stored AI consent. Every number is computed from messages in Python; Gemini returns prose only. | 9 |
| `GET /api/chats/{chat_id}/ask` | **Implemented.** `{ai_available,ai_consent_at}` readiness. | 10 |
| `POST /api/chats/{chat_id}/ask` | **Implemented.** Body `{question,participant_id?,consent}`; FTS5 retrieves a bounded set of messages and adjacent context, then Gemini answers with validated message citations. Evidence is re-read from the database. | 10 |
| `GET /api/chats/{chat_id}/lore` | Conversation-map archive of running jokes, references, nicknames, traditions, incidents and periods, with message evidence re-read from the DB. Returns `map_required` until stage 1 is ready. | 9 |
| `POST /api/chats/{chat_id}/ask` | Grounded Q&A with evidence | 10 |
| `GET /api/artifacts/{artifact_id}` | Fetch any generated artifact | 4+ |
