# Completion criteria (goal.md §12)

Checked in Phase 12 on 2026-12-12. "Live" means real Gemini (`gemini-3.1-flash-lite`, free tier)
on the fictional 427-message, 4-person group chat, used in the browser through the production
Next.js build. The owner's real export was **not** sent to Gemini.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Real WhatsApp `.txt` upload | Verified | Browser upload through the production proxy; the owner's real iPhone export parsed locally (aggregate check only, Phase 2); a 48 MB / 613k-message export uploaded in 16–17 s |
| 2 | Correct parsing of supported exports | Verified | Parser unit tests (Android/iOS, 12/24 h, DMY/MDY/YMD, UTF-8/UTF-16, multiline, system events); real export checked in aggregate |
| 3 | Actual participant detection | Verified | Parser tests; live chat detected Asha/Ravi/Meena/Kabir and counts match per-person totals |
| 4 | Real Gemini integration | Verified (text) | Live browser journey: map, group, profile, universe, Wrapped and its rewrite, Ask. `pytest -m live` passes individually; back-to-back runs can hit free-tier per-minute limits |
| 5 | Structured, validated outputs | Verified | Pydantic schemas, cited-ID validation, evidence QA; the live run showed downgraded/removed claims ("limited support", omitted pairings) |
| 6 | Individual analysis | Verified | Live profile for one person: measured stats kept separate from the AI interpretation, evidence attached |
| 7 | Group analysis | Verified | Live group portrait with evidence review |
| 8 | Fictional universe generation | Verified | Live Sitcom / Comedy universe |
| 9 | Character assignments | Verified | Live cast of 4 with evidence-checked assignments |
| 10 | Storyline and episodes | Verified | Live setting, conflict, season arc, 3 episodes, finale and post-credit scene |
| 11 | Character compatibility | Verified | Live: 3 pairings kept; 2 without evidence were left out and named in the UI (fixed in Phase 12; it previously failed the whole universe) |
| 12 | Wrapped with real statistics | Verified | Live 2024 recap: 427 messages, per-person counts sum to 427, numbers computed in Python |
| 13 | Group lore | Verified | Live Lore page built from the stage-1 map with evidence |
| 14 | Ask AI over real data | Verified | Live grounded answer with 8 evidence messages from FTS retrieval |
| 15 | Working frontend/backend integration | Verified | Playwright E2E (dev server); manual live journey on the production build |
| 16 | Proper error handling | Verified | Failure-injection tests for every AI error category and an unexpected exception; safe messages with request IDs; retry controls in the UI |
| 17 | Privacy and security controls | Verified | Session isolation, consent gates, rate limits (429), CSP and security headers, `no-store` API responses, deletion tests that scan every file in the data directory for leftover text; the live run's data directory and logs held no message text or names after deletion |
| 18 | Reliable large-export handling | Verified | 48 MB / 613k messages: upload 16–17 s, statistics in the background (about 60 s) with a progress state, delete 4 s. The backend used about 1 GB of RAM |
| 19 | Automated tests | Verified | Backend 202 passed (12 live tests deselected and run separately); frontend 28 unit tests; 1 Playwright E2E with axe |
| 20 | Production build and deployment documentation | Verified (build and docs); **not deployed** | `next build --webpack` passes and was run with `next start`; `docs/DEPLOYMENT.md`. The hosting target is an owner decision |

## Outside the 20 criteria

- **Character artwork (Phase 8):** blocked. The free-tier key cannot use the image model; the
  UI says artwork may be unavailable. Needs the owner's billing decision.
- **Real export through Gemini:** not done, by design, without the owner's explicit yes.
