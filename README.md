# Your Chat Universe

Upload an exported WhatsApp conversation and discover the personalities behind the messages — then
see your whole friend group reimagined as an anime, sitcom, fantasy kingdom, superhero universe or
horror movie.

> **Development status:** planning complete (Phase 0 of 12). **No features are usable yet.**
> Progress is tracked in [`plan.md`](plan.md).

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
Python 3.15+, Node.js 26+, and a Google Gemini API key (from Phase 3 onward).

## Installation, configuration and commands
Added in Phase 1 once the project foundation exists.

## Privacy
Chats are private data about several people. The app requires you to confirm you have permission
to analyse a conversation, does not keep the uploaded file, never logs message contents, lets you
delete everything at any time, and sends messages to Google Gemini only for analysis. Details:
[`docs/SECURITY_AND_PRIVACY.md`](docs/SECURITY_AND_PRIVACY.md).

## Documentation
[`goal.md`](goal.md) requirements · [`plan.md`](plan.md) roadmap ·
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/AI_PIPELINE.md`](docs/AI_PIPELINE.md) ·
[`AGENTS.md`](AGENTS.md) contributor/agent rules.

## Contributing
Read `AGENTS.md` first. Never commit real chat exports or secrets.

## Licence
MIT — see [`LICENSE`](LICENSE).
