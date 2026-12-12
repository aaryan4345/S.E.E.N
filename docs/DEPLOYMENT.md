# Deployment

Status: **live on this Mac at a permanent free address through Tailscale Funnel**:
`https://<mac>.<tailnet>.ts.net` (exact address: `deploy/mac/chat-universe.sh status`) (owner decision, 2026-12-12). The marker file
`~/.chat-universe/use-tailscale` selects this mode in `deploy/mac/chat-universe.sh`; Funnel is kept
in Tailscale's own config (`tailscale funnel --bg 3100`), so it survives script restarts and reboots,
and `stop` turns it off. The address is built from the Mac's name and the tailnet name, so renaming
the Mac in Tailscale changes it. One-time setup: install the Tailscale app, sign in, approve Funnel
for the tailnet at the link `tailscale funnel` prints.

Verified through Funnel from a public DNS resolver (2026-12-12): page, health, a fictional upload,
statistics and delete (204, then 404), `Secure` + `HttpOnly` session cookie, and the restart path
keeps the address. Measured forwarding: Funnel **replaces** `X-Forwarded-For` with the visitor's
public IP (a forged entry is dropped; one entry arrives, equal to the caller's public IP) and adds
`Tailscale-Funnel-Request`, so `TRUSTED_PROXY_HOPS=1` stays correct.

Earlier (before Tailscale): a Cloudflare quick tunnel, kept as the fallback when the marker file is
absent. A quick tunnel needs no Cloudflare account. Its random `*.trycloudflare.com` address changes on
every tunnel restart (`deploy/mac/chat-universe.sh status` prints it), and Cloudflare intends it
for testing. Moving to a stable address on the owner's own domain is the named-tunnel setup
below, and needs a Cloudflare account and a domain. The general requirements further down apply
to any host.

Verified through the quick tunnel: health (`environment: production`), CSP and frame headers,
`no-store` on the API, `Secure` + `HttpOnly` session cookie, a fictional upload, statistics and
delete, and production logs free of names and message text. A new quick tunnel's address took
about 75 s to resolve. Measured forwarding: Cloudflare appends the visitor's IP as the
right-most `X-Forwarded-For` entry (a forged entry stays to its left) and sends
`CF-Connecting-IP`, so `TRUSTED_PROXY_HOPS=1` is correct.

## This Mac + Cloudflare Tunnel

Cloudflare Containers were considered and rejected: their disk is ephemeral (a fresh disk on
every wake), and SQLite cannot safely live on an R2 FUSE mount. The tunnel keeps the app
unchanged: Cloudflare terminates HTTPS on your domain and forwards requests over an outbound
connection to `cloudflared` on the Mac, so no router ports are opened.

```
visitor ──HTTPS──▶ Cloudflare edge ──tunnel──▶ cloudflared ──▶ Next.js 127.0.0.1:3100 ──▶ backend 127.0.0.1:8100
```

Everything runs from `deploy/mac/chat-universe.sh` (`build`, `start`, `stop`, `status`):

- Production settings: `APP_ENV=production` (secure cookies, API docs off, key required), one
  backend worker, `TRUSTED_PROXY_HOPS=1`, and `gemini-3.1-flash-lite` for text unless
  `backend/.env` sets `GEMINI_TEXT_MODEL` / `GEMINI_FAST_MODEL` (on the free tier
  `gemini-3.5-flash` took 10–180 s per call and ran out of daily quota). The Gemini key still
  comes from `backend/.env`.
- `restart` restarts backend and frontend but keeps the tunnel, so a quick tunnel's address
  stays the same; `stop` + `start` gives a quick tunnel a new address. The Tailscale address never
  changes.
- Data, logs, pid files, the tunnel token and the `cloudflared` binary live in
  `~/.chat-universe/` (mode 700), separate from the development database in `data/`.
- Both servers listen on 127.0.0.1 only. `caffeinate -i` prevents idle sleep while the backend
  runs; the site is down whenever the Mac sleeps, shuts down or loses its connection.
- `cloudflared` 2026.12.0 was installed to `~/.chat-universe/bin` from Cloudflare's GitHub
  release; the binary's SHA-256 matched the release notes and it is signed by Cloudflare Inc.
  (Developer ID `68WVV388M8`).

Stable address on your own domain (named tunnel), one-time setup in the Cloudflare dashboard:

1. Add your domain to Cloudflare (its nameservers must point to Cloudflare).
2. Zero Trust → Networks → Tunnels → create a tunnel of type Cloudflared and name it.
3. On the install step, copy the shown command (it contains the token). In Terminal run
   `pbpaste | grep -oE 'eyJ[A-Za-z0-9+/_=-]+' > ~/.chat-universe/tunnel-token && chmod 600 ~/.chat-universe/tunnel-token`
   so the token goes straight from the clipboard into the file. Don't run the shown install
   command: it would install a system service, and the script runs the tunnel instead.
4. Add a public hostname (for example `chat.yourdomain.com`) with service type HTTP and URL
   `127.0.0.1:3100`.
5. Run `deploy/mac/chat-universe.sh stop` then `start`.

Starting after a reboot: run `deploy/mac/chat-universe.sh start`. It is not started at login
automatically, because a launch agent running Python from `~/Documents` needs macOS folder
access for Python (see `memory.md`).

Updating the app: `git pull`, then `stop`, `build`, `start`.

## Shape of a deployment

```
browser ──HTTPS──▶ edge (TLS, HSTS) ──▶ Next.js server (frontend/, `next start`)
                                           │  /api/* rewritten to BACKEND_URL
                                           ▼
                                        FastAPI backend (backend/, one uvicorn process)
                                           │
                                           ▼
                                        DATA_DIR on a persistent volume (SQLite + WAL)
```

- The browser only talks to the Next.js origin. The backend should not be reachable from the
  internet; bind it to a private interface or localhost.
- **Run exactly one backend process** (`uvicorn ... --workers 1`, no gunicorn worker pool).
  The job runner, the analytics locks and the rate limiter all live in memory in that process.
  Several processes would run jobs twice and multiply the rate limits.
- SQLite needs a local disk. Network filesystems (NFS, SMB) break its locking; use a block
  volume.

## Requirements

| Resource | Guidance |
|---|---|
| Python | 3.15 (the version the backend is tested on) |
| Node.js | 26 for building and running the frontend |
| Memory | 1.5 GB or more for the backend. A 48 MB export (613k messages) peaked near 1 GB while statistics were computed |
| Disk | Persistent volume for `DATA_DIR`; allow about 5 times the largest upload for the database plus WAL |
| Outbound network | HTTPS to `generativelanguage.googleapis.com` (Gemini) |

## Backend configuration

Copy `backend/.env.example` and set at least:

| Variable | Production value |
|---|---|
| `APP_ENV` | `production`. Startup fails if the Gemini key is missing or cookies are not secure, and the API docs routes are turned off |
| `GEMINI_API_KEY` | From the platform's secret store, never committed |
| `GEMINI_TIER` | `free` or `paid`. On the free tier Google may use submitted content; the upload page says so |
| `DATA_DIR` | A path on the persistent volume |
| `SESSION_COOKIE_SECURE` | Leave unset (defaults to `true` in production) |
| `TRUSTED_PROXY_HOPS` | The number of proxies **you** run that append the client IP to `X-Forwarded-For` (usually `1` for one load balancer or nginx/Caddy). Next.js does not count. With `0`, every request appears to come from the Next.js server, so per-IP limits act as one global limit |
| `RATE_LIMIT_*` | Defaults: 20 uploads and 60 AI requests per session per hour, 600 requests per IP per minute, IP limits 5 times the session limits |
| `MAX_UPLOAD_MB` | Default 50; uploads over it get a 413 |
| `DATA_RETENTION_DAYS` | Default 7; expired chats are purged at startup and then every `RETENTION_SWEEP_MINUTES` |
| `AUTO_MIGRATE` | `true` runs Alembic migrations at startup. Alternatively run `alembic upgrade head` as a release step and set it to `false` |

Start command (from `backend/`):

```bash
.venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Health check: `GET /api/health` returns 200 with `database: "ok"` and `ai_configured: true`.

## Frontend configuration

`BACKEND_URL` tells the Next.js server where the backend is (default `http://127.0.0.1:8000`).
Set it for both the build and the start command, because rewrites are resolved at build time.

```bash
cd frontend && npm ci && BACKEND_URL=http://127.0.0.1:8000 npx next build --webpack
BACKEND_URL=http://127.0.0.1:8000 npx next start -H 0.0.0.0 -p 3000
```

`--webpack` is used because Turbopack's CSS worker could not run in the development
environment; Tailwind is wired for webpack through `postcss.config.mjs`.

The Next.js server already sends a Content-Security-Policy (`frame-ancestors 'none'`,
`object-src 'none'`, same-origin connections only), `X-Frame-Options: DENY`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, a restrictive
`Permissions-Policy`, and `Cross-Origin-Opener-Policy: same-origin`. API responses add
`Cache-Control: no-store`.

## Edge

- Terminate TLS at the edge and redirect HTTP to HTTPS. The session cookie is `Secure` in
  production, so the app will not work over plain HTTP.
- Add `Strict-Transport-Security` at the edge (the app does not send it, so local HTTP
  development keeps working).
- Allow request bodies of at least `MAX_UPLOAD_MB` and a timeout of at least 60 s for
  `POST /api/chats`. A 48 MB export took about 17 s to upload and parse.
- Do not cache `/api/*`.
- Append the client IP to `X-Forwarded-For` and set `TRUSTED_PROXY_HOPS` to match.

## Data, backups and deletion

- Deleting a chat (or `DELETE /api/me`, or expiry) removes its rows, purges the search
  index, and truncates the WAL. SQLite `secure_delete` zeroes the freed pages. The database
  file does not shrink. To return space to the OS, run `VACUUM` during a quiet period; it
  needs free disk equal to the database size and blocks writes while it runs.
- Backups: use `sqlite3 chat_universe.db ".backup '/path/backup.db'"` (safe while running),
  not a plain file copy. **A backup keeps deleted chats until the backup itself expires.**
  Keep backup retention no longer than `DATA_RETENTION_DAYS`, or skip backups: the data is
  user-uploaded and can be uploaded again.
- Logs contain IDs, counts, timings and error categories, never message text or names.

## Release checklist

1. Backend checks: `pytest`, `ruff check .`, `ruff format --check .`, `mypy`.
2. Frontend checks: `npm run lint`, `npm run typecheck`, `npm test`, `npx next build --webpack`,
   `npm run test:e2e`.
3. Deploy the backend and run migrations (or rely on `AUTO_MIGRATE`).
4. Deploy the frontend with `BACKEND_URL` set.
5. Check `https://<host>/api/health` through the edge, and check the response headers with
   `curl -I https://<host>/`.
6. Upload a synthetic export, open Statistics, then delete it.

## Not covered yet

- Horizontal scaling. It would need a shared rate limiter and job queue, and a server database
  instead of SQLite.
- Image generation (Phase 8) is blocked on the owner's Gemini billing decision. The UI marks
  artwork as possibly unavailable.
