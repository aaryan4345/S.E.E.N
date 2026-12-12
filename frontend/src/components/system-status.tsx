"use client";

import { useEffect, useState } from "react";
import { fetchHealth, type HealthResponse } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "ready"; health: HealthResponse }
  | { kind: "unreachable" };

type Tone = "ok" | "warn" | "error" | "pending";

const toneClass: Record<Tone, string> = {
  ok: "bg-ok",
  warn: "bg-warn",
  error: "bg-error",
  pending: "bg-ink-faint animate-pulse",
};

function Row({ label, value, tone }: { label: string; value: string; tone: Tone }) {
  return (
    <div className="flex items-center justify-between gap-6 py-1">
      <dt className="whitespace-nowrap text-ink-muted">{label}</dt>
      <dd className="flex items-center gap-2 whitespace-nowrap font-medium">
        <span aria-hidden className={`inline-block size-1.5 rounded-full ${toneClass[tone]}`} />
        {value}
      </dd>
    </div>
  );
}

/** Live status of the backend, read from the real /api/health endpoint. */
export function SystemStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal).then(
      (health) => setState({ kind: "ready", health }),
      (error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState({ kind: "unreachable" });
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const api: [string, Tone] =
    state.kind === "loading"
      ? ["Checking…", "pending"]
      : state.kind === "unreachable"
        ? ["Unreachable", "error"]
        : ["Connected", "ok"];
  const database: [string, Tone] =
    state.kind === "ready"
      ? state.health.database === "ok"
        ? ["Ready", "ok"]
        : ["Unavailable", "error"]
      : ["—", "pending"];
  const ai: [string, Tone] =
    state.kind === "ready"
      ? state.health.ai_configured
        ? ["Configured", "ok"]
        : ["Not configured", "warn"]
      : ["—", "pending"];

  return (
    <section aria-labelledby="system-status-heading" className="w-full text-sm sm:w-72">
      <div className="mb-1 flex items-center justify-between">
        <h2
          id="system-status-heading"
          className="font-mono text-xs uppercase tracking-[0.14em] text-ink-muted"
        >
          System status
        </h2>
        {state.kind === "unreachable" && (
          <button
            type="button"
            onClick={() => {
              setState({ kind: "loading" });
              setAttempt((n) => n + 1);
            }}
            className="text-xs font-medium text-signal underline-offset-4 hover:underline"
          >
            Retry
          </button>
        )}
      </div>
      <dl aria-live="polite" aria-busy={state.kind === "loading"}>
        <Row label="API" value={api[0]} tone={api[1]} />
        <Row label="Database" value={database[0]} tone={database[1]} />
        <Row label="AI analysis" value={ai[0]} tone={ai[1]} />
      </dl>
      {state.kind === "ready" && (
        <p className="mt-2 font-mono text-xs text-ink-faint">v{state.health.version}</p>
      )}
    </section>
  );
}
