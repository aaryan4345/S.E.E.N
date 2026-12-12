# External Dependencies

Statuses: NOT STARTED / BLOCKED / AWAITING USER / VERIFIED. Never mark VERIFIED without running the
verification method.

| Dependency | Purpose | Phase | Owner | Setup | Verification | Status |
|---|---|---|---|---|---|---|
| Python 3.15.2 + pip | Backend runtime | 1 | AGENT | Already installed (`/Library/Frameworks/Python.framework`) | `python3 --version`; wheels for pydantic-core, sqlalchemy, google-genai, fastapi, uvicorn downloaded OK for cp315 arm64 in Phase 0 | VERIFIED (availability) |
| Node 26.15 + npm 11.21 | Frontend runtime | 1 | AGENT | Already installed | `node --version`; `npm view next version` → 16.5.1 reachable | VERIFIED (availability) |
| SQLite (FTS5) | Database + search | 1 | AGENT | Bundled with Python (lib 3.53.4) | `CREATE VIRTUAL TABLE ... USING fts5` succeeded in the venv Python | VERIFIED |
| Python/npm packages | Libraries | 1+ | AGENT | `pip install -e .[dev]`, `npm install` | Installed; tests, lint, types and `next build` pass | VERIFIED (Phase 1 set) |
| macOS folder access for Python (optional) | Lets the Claude app's preview pane start the backend from `.claude/launch.json` | 1+ | USER (optional) | System Settings → Privacy & Security → Files & Folders (or Full Disk Access) → allow the Python app at `/Library/Frameworks/Python.framework/Versions/3.15` | `preview_start backend` starts without `PermissionError` | NOT REQUIRED (backend runs fine from a shell) |
| Real WhatsApp export sample | Verify the parser against a genuine export (not only synthetic fixtures) | 2 | **USER** (optional, recommended) | WhatsApp → chat → Export chat → Without media; save the `.txt` in `private_samples/` (gitignored) | Agent parses it locally and reports only aggregate results (participant count, formats, warnings) — never contents | DONE (2026-12-12, verified) |
| **Gemini API key** | All AI features | 3 (needed before Phase 3 can be verified) | **USER** | See "Gemini API key" below | `GET /api/health` reports `ai_configured: true`; live structured-call test passes | KEY CONFIGURED + ACCEPTED (2026-12-12: `ai_configured: true`; `models.list` returned 70 models). Live structured call: PASSED (Phase 3, 5/5 live tests) |
| Gemini billing tier decision | Privacy (free-tier data use) + rate limits | 3 | **USER** | Decide free vs paid tier in Google AI Studio | Owner confirmation recorded in `memory.md` | DONE — owner chose **free tier** (2026-12-12) |
| Gemini image model access | Phase 8 visuals | 8 | **USER (account owner; parent/guardian review where applicable)** / AGENT (verify) | Current free-tier key cannot use `gemini-3.1-flash-image`. Account owner decides whether to review current [Google Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) and enable billing. Agent will not change billing or make paid requests without explicit authorization. | Rerun live synthetic image test, then verify generated image through session-protected route and UI | AWAITING USER DECISION |
| Hosting/deployment target | Production deploy | 12 | **USER** (optional: Cloudflare account + domain for a stable address) / AGENT (scripts, verify) | This Mac + **Tailscale Funnel** at the permanent free address https://<mac>.<tailnet>.ts.net (see `deploy/mac/chat-universe.sh status`) (owner installed Tailscale, signed in and approved Funnel, 2026-12-12). Fallback: Cloudflare quick tunnel. Named-tunnel steps in `docs/DEPLOYMENT.md`; the token goes in `~/.chat-universe/tunnel-token`, never in chat | Through the tunnel: health, headers, cookie, XFF, fictional upload/stats/delete | VERIFIED (Tailscale Funnel, 2026-12-12: page, health, upload/stats/delete, cookie, XFF); own domain NOT NEEDED |
| cloudflared 2026.12.0 | Tunnel client on this Mac | 12 | AGENT (owner approved the download) | Installed to `~/.chat-universe/bin/cloudflared`; SHA-256 of the binary matches the release notes; signed by Cloudflare Inc. (68WVV388M8) | `cloudflared --version` | VERIFIED (installed) |
| GitHub CLI (`gh`) | Optional PR workflow | — | USER (optional) | Not installed; not required | — | NOT REQUIRED |
| Gemini free-tier quota for Phase 6 live verification | Run group/pair analysis against a synthetic chat only | 6 | AGENT | Used `GEMINI_TEXT_MODEL=gemini-3.1-flash-lite` for the live test; never use the owner's private export for this check | Group and pair outputs complete with validated citations | VERIFIED (2026-12-12: test passed, 1 passed in 15.48s) |

## Gemini API key (for Phase 3)

For Phase 8 image generation, the configured model is `gemini-3.1-flash-image`. Google currently
lists this model as unavailable on the free tier, and the live synthetic check confirmed the
configured key cannot generate images. Any billing-tier change is an owner-side action; do not
enable billing or run paid image requests without explicit authorization.

1. Go to https://aistudio.google.com/apikey and sign in with your Google account.
2. Click **Create API key** (choose or create a Google Cloud project when asked).
3. In this repo, copy `backend/.env.example` to `backend/.env` (created in Phase 1).
4. Paste the key as `GEMINI_API_KEY=...` in `backend/.env`. Do **not** paste it in chat.
5. Tell the agent "key added". The agent verifies by calling the health endpoint and a live test.

`backend/.env` is gitignored; the key is only read by the backend.
