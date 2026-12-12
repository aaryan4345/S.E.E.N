# Database Schema

Status: `sessions` (`0001`), `chats`, `participants`, `messages` (`0002`), `ai_calls` (`0003`),
`analytics`, `artifacts`, `jobs` (`0004`), and `image_assets` (`0005`) **implemented**;
`chats.ai_consent_at` added in `0004`.
Implemented `artifacts` has no `qa`/`status`/`superseded_by` yet (added when needed); `jobs` has
`error_message` (user-safe text) and `artifact_id`.
Others are design. Implemented columns differ slightly from the draft: `chats` has
`participant_message_count`, `first_message_at`, `last_message_at`, `warnings` (JSON); `messages`
has an integer surrogate `id` (used by the FTS5 external-content table), `ordinal` unique per chat,
`sent_at` (naive exporter-local time); no `ts_confidence` column (ambiguity is a chat-level warning).
`messages_fts` is implemented in migration `0006` as an external-content FTS5 index with
insert/update/delete synchronization triggers. Migration `0007` drops the insert trigger: uploads
index all of a chat's messages in one statement after the bulk insert (update/delete triggers
remain). Migration `0008` rebuilds the index once so text of previously deleted messages is
purged; later deletes run the FTS `optimize` command. Migrations live in `backend/alembic/versions/`
with `000N_` revision ids.
Phases 5–7 add no tables: profiles, group/pair results and universe drafts are `artifacts` with
their respective kinds. Phase 8 adds only image metadata; the generated image bytes live outside the
database in the private data directory and are deleted with their chat. Profiles use `artifacts`
with kinds `behaviour_part`, `observations`,
`personality_profile`, `character_matches`, `roasts` (subject = participant id, e.g. `p3`); group
outputs use `group_analysis` (subject `group`) and `pair_analysis` (subject sorted IDs such as
`p1:p3`). Jobs include `participant_profile`, `participant_roasts`, `group_analysis`, and
`pair_analysis` (pair params `{participant_a, participant_b}`).
SQLite (WAL, foreign keys ON) locally; schema kept Postgres-compatible except the FTS5 table.

| Table | Key columns | Notes |
|---|---|---|
| `sessions` | `id` UUID PK, `token_hash` (unique), `created_at`, `last_seen_at` | Anonymous browser owner. Raw token never stored. |
| `chats` | `id` UUID PK, `owner_session_id` FK, `title`, `chat_type` (`group`/`direct`), `source_format` (e.g. `android_dash_24h_dmy`), `message_count`, `first_ts`, `last_ts`, `parser_version`, `created_at`, `expires_at` | No original filename stored beyond a sanitised display title. |
| `participants` | `id` UUID PK, `chat_id` FK, `local_id` (`p1`…), `display_name`, `message_count`, `first_seen_message_ordinal` | Unique (`chat_id`, `local_id`). |
| `messages` | `chat_id` FK, `ordinal` int (PK with chat_id), `ts`, `ts_confidence`, `participant_id` FK nullable, `kind` enum, `text`, `is_edited` | `local message id` = `m{ordinal}`. System messages have null participant. |
| `messages_fts` | FTS5 virtual table over `text` (content=`messages`) | Retrieval for Ask AI / evidence. |
| `analytics` | `chat_id` PK, `version`, `data` JSON | Deterministic statistics snapshot. |
| `artifacts` | `id` UUID PK, `chat_id` FK, `kind`, `subject` (`chat`, `p3`, `p1:p4`, universe key), `prompt_version`, `schema_version`, `model_id`, `config_hash`, `data` JSON, `qa` JSON, `status`, `created_at` | Unique cache key over (`chat_id`,`kind`,`subject`,`prompt_version`,`schema_version`,`model_id`,`config_hash`) for the current artifact; regenerations keep history via `superseded_by`. |
| `jobs` | `id` UUID PK, `chat_id` FK, `kind`, `params` JSON, `status` (`queued`/`running`/`succeeded`/`failed`/`cancelled`), `progress_done`, `progress_total`, `step_label`, `error_category`, `error_message_safe`, timestamps | Progress is written by real pipeline steps. |
| `ai_calls` | **Implemented (`0003`).** `id`, `job_id` (nullable FK → `jobs`, `SET NULL`; `0004`), `task`, `model_id`, `prompt_name`, `prompt_version`, `attempt`, `status` (ok/error/invalid), `error_category`, `input_tokens`, `output_tokens`, `thinking_tokens`, `latency_ms`, `cost_estimate_usd` (0 on free tier, NULL if price unknown), `created_at` | One row per HTTP attempt. No prompt/response content. |
| `image_assets` | **Implemented (`0005`).** `id` UUID PK, `chat_id` FK, `universe_artifact_id` FK, `subject` (`poster` or participant id), `storage_key`, `mime_type`, `model_id`, `prompt_hash`, `visual_spec` JSON, `created_at` | Unique per universe artifact and subject. Bytes live under the private `data/images/<chat_id>/` directory; both foreign keys cascade. Paths use generated UUIDs and are resolved under the configured data root. |

All child tables `ON DELETE CASCADE` from `chats`; deleting a session cascades to its chats.
