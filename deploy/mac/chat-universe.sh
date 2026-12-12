#!/bin/bash
# Run S.E.E.N. in production mode on this Mac, behind Tailscale Funnel or a Cloudflare Tunnel.
#
#   deploy/mac/chat-universe.sh build    # build the frontend for production
#   deploy/mac/chat-universe.sh start    # start backend, frontend and tunnel
#   deploy/mac/chat-universe.sh stop     # stop all three
#   deploy/mac/chat-universe.sh restart  # restart backend and frontend, keep the tunnel
#   deploy/mac/chat-universe.sh status   # show what is running and the health check
#
# Everything listens on 127.0.0.1 only; the tunnel is the only way in. The Gemini key stays in
# backend/.env; production settings below override the rest of that file.
#
# Tunnel modes (the first that applies wins):
#   - Tailscale Funnel (free, permanent https://<mac>.<tailnet>.ts.net address): install the
#     Tailscale app, sign in, then `touch ~/.chat-universe/use-tailscale`. Funnel is configured in
#     Tailscale itself (it survives restarts of this script and of the Mac); `stop` turns it off.
#   - Named tunnel (your own domain): put the tunnel token from the Cloudflare dashboard in
#     ~/.chat-universe/tunnel-token (chmod 600). cloudflared reads it from that file, so it never
#     appears on a command line.
#   - Quick tunnel (no account, random *.trycloudflare.com address, for testing): no token file.
#     The address is printed by `status`.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HOME_DIR="${CHAT_UNIVERSE_HOME:-$HOME/.chat-universe}"
DATA_DIR="$HOME_DIR/data"
LOG_DIR="$HOME_DIR/logs"
RUN_DIR="$HOME_DIR/run"
TOKEN_FILE="$HOME_DIR/tunnel-token"
TAILSCALE_FLAG="$HOME_DIR/use-tailscale"
BACKEND_PORT="${BACKEND_PORT:-8100}"
FRONTEND_PORT="${FRONTEND_PORT:-3100}"
BACKEND_URL="http://127.0.0.1:$BACKEND_PORT"
FRONTEND_URL="http://127.0.0.1:$FRONTEND_PORT"
FRAMEWORK_PY="/Library/Frameworks/Python.framework/Versions/3.15/bin/python3"
# cloudflared installed by the setup steps in docs/DEPLOYMENT.md, else from PATH.
export PATH="$HOME_DIR/bin:$PATH"

mkdir -p "$DATA_DIR" "$LOG_DIR" "$RUN_DIR"
chmod 700 "$HOME_DIR"

python_cmd() {
  # Prefer the project venv; fall back to the framework Python with the venv's packages (this
  # checkout's venv scripts can point at another folder).
  local venv_py="$REPO/backend/.venv/bin/python"
  if "$venv_py" -c "import uvicorn" >/dev/null 2>&1; then
    echo "$venv_py"
  else
    echo "$FRAMEWORK_PY"
  fi
}

is_running() { [[ -f "$RUN_DIR/$1.pid" ]] && kill -0 "$(cat "$RUN_DIR/$1.pid")" 2>/dev/null; }

wait_for() {
  local url="$1" name="$2"
  for _ in $(seq 1 60); do
    curl -sf "$url" >/dev/null 2>&1 && return 0
    sleep 0.5
  done
  echo "$name did not become healthy; see $LOG_DIR/$name.log" >&2
  return 1
}

build() {
  echo "Building the frontend (BACKEND_URL=$BACKEND_URL)…"
  (cd "$REPO/frontend" && BACKEND_URL="$BACKEND_URL" npx next build --webpack)
  # The /api rewrite target is fixed at build time; remember which one this build uses.
  echo "$BACKEND_URL" >"$RUN_DIR/built-for"
}

start_backend() {
  if is_running backend; then echo "backend already running"; return; fi
  local py; py="$(python_cmd)"
  (
    cd "$REPO/backend"
    export PYTHONPATH="$REPO/backend/.venv/lib/python3.15/site-packages:$REPO/backend"
    export APP_ENV=production DATA_DIR="$DATA_DIR" AUTO_MIGRATE=true
    # cloudflared -> Next.js -> backend: Cloudflare's edge appends the visitor's IP to
    # X-Forwarded-For, which is the right-most entry when it reaches the backend.
    export TRUSTED_PROXY_HOPS="${TRUSTED_PROXY_HOPS:-1}"
    # Speed: on the free tier gemini-3.5-flash took 10-180 s per call (timeouts, server errors,
    # daily quota exhausted); gemini-3.1-flash-lite answered in 1-9 s and passed the full live
    # journey. A model set in backend/.env (or the environment) still wins.
    for var in GEMINI_TEXT_MODEL GEMINI_FAST_MODEL; do
      if [[ -z "${!var:-}" ]] && ! grep -qE "^${var}=" "$REPO/backend/.env" 2>/dev/null; then
        export "$var=gemini-3.1-flash-lite"
      fi
    done
    nohup "$py" -m uvicorn app.main:create_app --factory --host 127.0.0.1 \
      --port "$BACKEND_PORT" --workers 1 --no-server-header >>"$LOG_DIR/backend.log" 2>&1 &
    echo $! >"$RUN_DIR/backend.pid"
  )
  wait_for "$BACKEND_URL/api/health" backend
  echo "backend  $BACKEND_URL"
}

start_frontend() {
  if is_running frontend; then echo "frontend already running"; return; fi
  if [[ ! -f "$REPO/frontend/.next/BUILD_ID" || "$(cat "$RUN_DIR/built-for" 2>/dev/null)" != "$BACKEND_URL" ]]; then
    build
  fi
  (
    cd "$REPO/frontend"
    BACKEND_URL="$BACKEND_URL" nohup npx next start -H 127.0.0.1 -p "$FRONTEND_PORT" \
      >>"$LOG_DIR/frontend.log" 2>&1 &
    echo $! >"$RUN_DIR/frontend.pid"
  )
  wait_for "$FRONTEND_URL/api/health" frontend
  echo "frontend $FRONTEND_URL"
}

tailscale_cli() {
  if command -v tailscale >/dev/null 2>&1; then command -v tailscale
  elif [[ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]]; then echo /Applications/Tailscale.app/Contents/MacOS/Tailscale
  else return 1; fi
}
use_tailscale() { [[ -f "$TAILSCALE_FLAG" ]]; }

tailscale_url() {
  local ts; ts="$(tailscale_cli)" || return 1
  "$ts" status --json 2>/dev/null | "$FRAMEWORK_PY" -c 'import json,sys; n=json.load(sys.stdin)["Self"]["DNSName"].rstrip("."); print("https://"+n)'
}

start_funnel() {
  local ts
  if ! ts="$(tailscale_cli)"; then
    echo "Tailscale is not installed; running without a public address (local only)." >&2
    return
  fi
  # --bg keeps the funnel in Tailscale's own config, so no process of ours has to stay running.
  "$ts" funnel --bg --yes "$FRONTEND_PORT" >>"$LOG_DIR/tunnel.log" 2>&1 \
    || { echo "Tailscale Funnel could not start; see $LOG_DIR/tunnel.log" >&2; return 1; }
  echo "tunnel   $(tailscale_url) (Tailscale Funnel)"
}

stop_funnel() {
  local ts; ts="$(tailscale_cli)" || return 0
  "$ts" funnel --https=443 off >/dev/null 2>&1 && echo "stopped tailscale funnel" || true
}

start_tunnel() {
  if use_tailscale; then start_funnel; return; fi
  if is_running tunnel; then echo "tunnel already running"; return; fi
  if ! command -v cloudflared >/dev/null 2>&1; then
    echo "cloudflared is not installed; running without a tunnel (local only)." >&2
    return
  fi
  if [[ -f "$TOKEN_FILE" ]]; then
    nohup cloudflared tunnel --no-autoupdate run --token-file "$TOKEN_FILE" \
      >>"$LOG_DIR/tunnel.log" 2>&1 &
    echo $! >"$RUN_DIR/tunnel.pid"
    echo "tunnel   named tunnel (your domain, as routed in the Cloudflare dashboard)"
  else
    : >"$LOG_DIR/tunnel.log"
    nohup cloudflared tunnel --no-autoupdate --url "$FRONTEND_URL" >>"$LOG_DIR/tunnel.log" 2>&1 &
    echo $! >"$RUN_DIR/tunnel.pid"
    for _ in $(seq 1 30); do
      grep -qo 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG_DIR/tunnel.log" && break
      sleep 1
    done
    echo "tunnel   $(quick_url || echo 'starting… run status in a moment')"
  fi
}

quick_url() { grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG_DIR/tunnel.log" 2>/dev/null | tail -1; }

keep_awake() {
  # Prevent idle sleep while the backend runs (does not change any system setting).
  if ! is_running caffeinate; then
    nohup caffeinate -i -w "$(cat "$RUN_DIR/backend.pid")" >/dev/null 2>&1 &
    echo $! >"$RUN_DIR/caffeinate.pid"
  fi
}

stop_one() {
  if is_running "$1"; then
    local pid; pid="$(cat "$RUN_DIR/$1.pid")"
    pkill -TERM -P "$pid" 2>/dev/null || true  # npx starts next as a child process
    kill "$pid" 2>/dev/null || true
    echo "stopped $1"
  fi
  rm -f "$RUN_DIR/$1.pid"
}

status() {
  for name in backend frontend tunnel; do
    if is_running "$name"; then echo "$name: running (pid $(cat "$RUN_DIR/$name.pid"))"; else echo "$name: stopped"; fi
  done
  curl -sf "$FRONTEND_URL/api/health" && echo || echo "health: not reachable at $FRONTEND_URL"
  if use_tailscale; then
    local ts funnel=""
    ts="$(tailscale_cli)" && funnel="$("$ts" funnel status 2>/dev/null || true)"
    if [[ "$funnel" == *"Funnel on"* ]]; then echo "public address: $(tailscale_url) (Tailscale Funnel)"
    else echo "tailscale funnel: off"; fi
  elif is_running tunnel && [[ ! -f "$TOKEN_FILE" ]]; then echo "public address: $(quick_url)"; fi
}

case "${1:-}" in
  build) build ;;
  start) start_backend; start_frontend; start_tunnel; keep_awake ;;
  stop) stop_one tunnel; if use_tailscale; then stop_funnel; fi; stop_one frontend; stop_one caffeinate; stop_one backend ;;
  # Restart the app but keep the tunnel (a quick tunnel gets a new address when it restarts).
  restart) stop_one frontend; stop_one caffeinate; stop_one backend; start_backend; start_frontend; start_tunnel; keep_awake ;;
  status) status ;;
  *) echo "usage: $0 build|start|stop|restart|status" >&2; exit 2 ;;
esac
