# Security and Privacy

Status: controls for Phases 1–10 **implemented and tested**; remaining production controls are
tracked for Phase 12 verification.

## Data lifecycle

| Data | Where | Retention | Phase |
|---|---|---|---|
| Uploaded file bytes | Memory only during parsing (raw request body read with a hard cap — no multipart temp files); never logged | Discarded after parse | 2 ✅ |
| Parsed messages + participants | DB, scoped to owner session | Until user deletes or retention expiry (`DATA_RETENTION_DAYS`, default 7; hidden at expiry, purged hourly) | 2 ✅ |
| Analysis artifacts | DB | Same as chat; cascade-deleted with it | 4+ |
| Generated images | `data/images/<chat_id>/` | Same as chat; deleted with it | 8 |
| AI call telemetry | DB `ai_calls` | Token counts/latency/status only — no content | 3 |
| Logs | stdout | Request IDs, timings, error categories — **never message text, names or file contents** | 1 |
| Data sent to Gemini | Google | Subject to Google's terms; see note below | 3 |

**Gemini data-use note:** content sent via the Gemini API **free tier** may be used by Google to
improve its products; paid-tier usage is not used that way (per Google's Gemini API terms — owner
must confirm current terms). Because users upload other people's private chats, the owner must
choose the tier knowingly. **Decision (2026-12-12): free tier.** The consent text must therefore
state that messages are sent to Google and may be used by Google to improve its products.
**Implemented (Phase 4):** before a chat is first sent to Gemini the user must tick a separate
consent ("permission from the people in this chat to send it to Google Gemini"); the copy names
Google Gemini and, on the free tier, says Google may use the content. The API refuses AI analysis
(400 `consent_required`) until consent is given; the time is stored in `chats.ai_consent_at`.

## Controls

Implemented and tested in Phase 2: consent gate, per-session isolation (404 for others' chats),
chat deletion and delete-all with cascades, retention expiry + sweeper, size cap (413), `.txt` /
zip / binary / encoding / content validation, filenames used only as sanitised display titles,
upload logs containing counts only (test asserts no names or message text appear).

- **Consent:** upload endpoint rejects requests without an explicit consent flag; UI checkbox
  states the user has permission from the conversation participants. (Phase 2)
- **Access isolation:** anonymous browser session = random 256-bit token in an `HttpOnly`,
  `SameSite=Lax`, `Secure` (in prod) cookie; only its SHA-256 hash is stored. Every chat query is
  filtered by owner session; non-owned IDs return 404 (not 403) to avoid enumeration. IDs are
  random UUIDs. (Phase 1–2)
- **Deletion:** delete one chat (cascade: messages, artifacts, jobs, images) and "delete all my
  data". Retention sweeper deletes expired chats. (Phase 2, verified 12)
- **Upload validation:** max size (default 50 MB, configurable), `.txt` extension, UTF-8/UTF-16
  decoding with BOM handling, binary sniffing (NUL bytes / undecodable → reject), must contain at
  least one parseable WhatsApp line. Filenames are never used as filesystem paths. (Phase 2)
- **Path safety:** all stored files use server-generated names under a fixed root; resolved paths
  are checked to stay inside the root. (Phase 8)
- **Secrets:** only from environment variables; validated at startup with errors naming the
  missing variable but never its value; `.env` gitignored; key never sent to the browser. (Phase 1)
- **Prompt injection:** messages are serialised as JSON data inside a delimited block; system
  instruction declares them untrusted; no tools/function-calling exposed to the model; outputs are
  schema-validated and IDs verified, so injected text cannot change application behaviour beyond
  the content of a generated field. (Phase 3+)
- **Safe errors:** API errors return a category + request ID; stack traces only in dev logs.
- **Rate limiting:** in-memory sliding windows. Uploads (20/h) and AI requests (60/h) are
  limited per session and per IP (IP limit = 5 times the session limit, so clearing cookies does
  not reset it); every `/api` request is also limited per IP (600/min); `/api/health` is exempt.
  Over the limit returns 429 with `Retry-After`. Limits live in one process; see
  `docs/DEPLOYMENT.md` for `TRUSTED_PROXY_HOPS`. (Phase 12)
- **Headers:** the Next.js server sends a CSP (`default-src 'self'`, `object-src 'none'`,
  `frame-ancestors 'none'`, same-origin connections; `'unsafe-inline'` scripts because Next.js
  inlines hydration data and nonces would force dynamic rendering), `X-Frame-Options: DENY`,
  `nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy` and COOP. API responses add
  `Cache-Control: no-store` and `nosniff`. HSTS belongs at the TLS edge. (Phase 12)
- **Deletion on disk:** SQLite `secure_delete=ON` zeroes freed pages; after a delete the FTS
  index is optimized and the WAL truncated. Tested by scanning every file in the data directory
  for a marker word after deleting one chat, all data, or by expiry. Backups are outside this
  guarantee. (Phase 12)
- **CORS/CSRF:** same-origin via Next.js proxy; state-changing endpoints require JSON or multipart
  plus SameSite cookie; CORS allow-list from config.

## Content rules (analysis and entertainment)

Never generate or expose:
- Content targeting appearance, body image, health, disabilities, vulnerabilities, trauma, family
  circumstances, serious private disclosures.
- Inferences about sensitive attributes (religion, caste, ethnicity, sexuality, political views,
  health, finances) or psychological/medical diagnoses.
- Romantic or private-feeling inferences; popularity/hierarchy/status judgments from counts.
- Claims that fictional events really happened.

Shareable outputs (Phase 11) exclude raw quotes by default and pass through the QA filter.

The UI labels three kinds of content distinctly: **Observed** (evidence-backed), **Interpretation**
(AI reading of patterns), **Fiction** (entertainment).

Phase 6 group and pair claims validate cited message and participant IDs before saving; the API
re-reads cited messages from the database for display. A separate model-based claim-verdict QA pass
reviews cited evidence; unsupported, contradicted, duplicate, inappropriate and deterministically
blocked claims are removed, while weak claims remain labelled. Prompts prohibit romance, hierarchy,
status, and sensitive inferences. Versioned individual, group and pair prompts require participant
names or they/them pronouns rather than guessing pronouns from names.

Phase 7 universe generation uses the cached conversation map and group portrait plus any already
verified behavioural observations; it sends only a bounded message sample to Gemini. Character
and compatibility explanations cite supplied message IDs, receive a separate evidence QA pass,
and are re-read from the DB for display. The UI labels the output Fiction, and the prompt forbids
presenting invented events as real or turning private disclosures into plot points.

Phase 8 visuals are a separate, explicitly requested job. Prompts contain generated character-role
descriptors only, no participant names or message quotations, and prohibit inferring real appearance,
identity or likeness. Generated bytes are limited to 15 MB, checked against a supported image MIME
signature, stored under generated UUID names with owner-only permissions, and retrieved only through
the session-scoped chat route. Paths are checked under the configured image root. Chat deletion,
delete-all and retention cleanup remove the corresponding image directory. The live check found
the configured Gemini image model unavailable on the current free-tier key. Unavailable generation
leaves the text result intact; no paid request or billing change was made.

Phase 10 Ask AI requires stored Gemini consent (or consent on the Ask screen). Retrieval uses FTS5
and sends at most eight matching messages with one neighboring message on each side; the whole chat
is never sent for a question. Retrieved messages remain untrusted data under the shared prompt
preamble. Python accepts citations only for retrieved message IDs and re-reads cited evidence from
the database. A no-match question does not call Gemini.
