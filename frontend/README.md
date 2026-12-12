# Frontend — Your Chat Universe

Next.js (App Router) + TypeScript + Tailwind CSS. See the root [`README.md`](../README.md) for setup
and [`AGENTS.md`](../AGENTS.md) for conventions. The browser only calls same-origin `/api/*`, which
`next.config.ts` proxies to the FastAPI backend at `BACKEND_URL`.
