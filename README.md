# S.E.E.N. — Summarising Everything Everyone Neglected

_Formerly "Your Chat Universe"._

Upload an exported WhatsApp conversation and discover the personalities behind the messages — then
see your whole friend group reimagined as an anime, sitcom, fantasy kingdom, superhero universe or
horror movie.

> **Development status:** Phase 4 of 12 complete. Upload a WhatsApp export to see measured
> statistics and, after a separate consent step, an AI "conversation map" (topics, running jokes,
> nicknames, phases) where every point links to the real messages behind it. Personality reports
> come next. Progress: [`plan.md`](plan.md).

## Planned features
- **People** — evidence-backed personality profiles, behavioural patterns, fictional character
  matches and personalised (safe) roasts.
- **Group** — group personality, dynamics, inside jokes and evidence-backed awards.
- **Fictional Universe** — a full cast, roles, powers, story arcs, episodes and artwork for your
  group in the universe you pick.
- **Chat Wrapped** — a recap built from real, calculated statistics.
- **Lore** — the group's inside jokes, traditions and timeline.
- **Ask AI** — questions answered from your actual conversation, with message evidence.

Works with English, Hindi and Hinglish chats; all results are written in English.

## Technology
Next.js · React · TypeScript · Tailwind CSS · Python · FastAPI · Pydantic · SQLite · Google Gemini API

## Prerequisites
- Python 3.12+ (developed on 3.15)
- Node.js 24+ and npm (developed on Node 26)
- A Google Gemini API key — needed from Phase 3 onward

## Installation
```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```
```bash
cd frontend && npm install
```

## Configuration
```bash
cp backend/.env.example backend/.env
```
```bash
cp frontend/.env.example frontend/.env.local
```
Put your Gemini key in `backend/.env` as `GEMINI_API_KEY=...`. It is only ever read by the backend.
Check it (the key is never printed) with `cd backend && .venv/bin/python -m app.ai.check --smoke`.
On Google's free tier, Pro models have no quota and Google may use submitted content to improve its
products; set `GEMINI_TIER` accordingly.
The SQLite database is created automatically in `data/` (gitignored) on first start.

## Running in development
Backend (http://127.0.0.1:8000, API docs at `/api/docs`):
```bash
cd backend && .venv/bin/uvicorn app.main:create_app --factory --reload --port 8000
```
Frontend (http://localhost:3000, proxies `/api/*` to the backend):
```bash
cd frontend && npm run dev
```

## Testing and checks
```bash
cd backend && .venv/bin/pytest && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
```
```bash
cd frontend && npm test && npm run lint && npm run typecheck && npm run build
```

## Using the app
1. In WhatsApp, open the chat → ⋮ (Android) or the chat name (iPhone) → **Export chat** →
   **Without media**. iPhone exports arrive as a `.zip`: unzip it and use the `.txt` inside.
2. Open http://localhost:3000, drop the `.txt` file on the upload panel, confirm you have
   permission, and choose **Upload and read**.
3. The chat page shows the detected participants, what was read (message types, parse notes) and
   every message with its stable ID. Delete a chat, or all your data, at any time.

Supported: Android and iPhone exports, 12/24-hour clocks, day/month or month/day dates, multiline
messages, English/Hindi/Hinglish content and emoji, up to 50 MB. Group notifications are detected
for WhatsApp's English interface.

## Privacy
Chats are private data about several people. As features land, the app is designed to require
your confirmation that you have permission to analyse a conversation, not keep the uploaded file,
never log message contents, let you delete everything at any time, and send messages to Google
Gemini only for analysis. Already in place: no message contents in logs, secrets kept server-side,
and an anonymous per-browser session (only a hash of its token is stored). Details:
[`docs/SECURITY_AND_PRIVACY.md`](docs/SECURITY_AND_PRIVACY.md).

## Documentation
[`goal.md`](goal.md) requirements · [`plan.md`](plan.md) roadmap ·
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/AI_PIPELINE.md`](docs/AI_PIPELINE.md) ·
[`AGENTS.md`](AGENTS.md) contributor/agent rules.

## Contributing
Read `AGENTS.md` first. Never commit real chat exports or secrets.

## Licence
MIT — see [`LICENSE`](LICENSE).
