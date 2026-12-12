"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import {
  ApiError,
  getPeople,
  type AnalysisStatus,
  type PeopleState,
} from "@/lib/api";
import { formatNumber } from "@/lib/format";

type Load =
  | { kind: "loading" }
  | { kind: "ready"; state: PeopleState }
  | { kind: "error"; message: string };

const STATUS_TEXT: Record<AnalysisStatus, string> = {
  not_started: "Not analysed yet",
  queued: "Waiting to start",
  running: "Analysing…",
  failed: "Last attempt failed",
  ready: "Profile ready",
};

export function PeopleList() {
  const { chatId, chat } = useChat();
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getPeople(chatId).then(
      (state) => !cancelled && setLoad({ kind: "ready", state }),
      (error: unknown) =>
        !cancelled &&
        setLoad({
          kind: "error",
          message:
            error instanceof ApiError
              ? error.message
              : "People couldn't be loaded.",
        }),
    );
    return () => {
      cancelled = true;
    };
  }, [chatId, attempt]);

  // Keep statuses live while anyone's analysis is in progress.
  const busy =
    load.kind === "ready" &&
    load.state.people.some(
      (p) => p.status === "queued" || p.status === "running",
    );
  useEffect(() => {
    if (!busy) return;
    const timer = window.setTimeout(() => setAttempt((n) => n + 1), 3000);
    return () => window.clearTimeout(timer);
  }, [busy, load]);

  if (load.kind === "loading" || !chat) {
    return (
      <p className="py-16 text-center text-ink-muted" aria-busy="true">
        Loading…
      </p>
    );
  }
  if (load.kind === "error") {
    return (
      <p className="py-16 text-center text-ink-muted">
        {load.message}{" "}
        <button
          type="button"
          className="text-signal underline underline-offset-4"
          onClick={() => setAttempt((n) => n + 1)}
        >
          Retry
        </button>
      </p>
    );
  }

  const { state } = load;
  const eligible = state.people.filter((p) => p.eligible);
  const others = state.people.filter((p) => !p.eligible);

  return (
    <div className="space-y-10">
      <header className="max-w-2xl">
        <h2 className="font-display text-headline font-medium">People</h2>
        <p className="mt-3 leading-relaxed text-ink-muted">
          A personality profile describes how someone comes across{" "}
          <em>in this chat</em>: their habits, humour and role, each backed by
          the messages behind it. Then the fun part: fictional character matches
          and a roast. It never claims to know who they are outside the chat.
        </p>
        {!state.ai_available ? (
          <p className="mt-4 rounded-lg border border-line bg-paper-raised p-4 text-sm text-ink-muted">
            AI analysis isn’t set up on this server, so profiles can’t be built.
          </p>
        ) : !state.map_ready ? (
          <p className="mt-4 rounded-lg border border-line bg-paper-raised p-4 text-sm">
            Profiles build on the conversation map.{" "}
            <Link
              href={`/chats/${chatId}/story#map`}
              className="text-signal underline underline-offset-4"
            >
              Build the conversation map first
            </Link>
            .
          </p>
        ) : null}
      </header>

      <section aria-labelledby="eligible-heading">
        <h3 id="eligible-heading" className="sr-only">
          People with enough messages
        </h3>
        {eligible.length === 0 ? (
          <p className="text-sm text-ink-muted">
            Nobody has {state.min_text_messages} or more text messages yet, so
            no profile can be built honestly.
          </p>
        ) : (
          <ul className="divide-y divide-line border-y border-line">
            {eligible.map((p) => (
              <li key={p.id} className="pop-soft">
                <Link
                  href={`/chats/${chatId}/people/${p.id}`}
                  className="flex items-center justify-between gap-4 py-4 hover:bg-ink/[0.03] focus-visible:bg-ink/[0.03]"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-medium">
                      {p.display_name}
                    </span>
                    <span className="block text-xs text-ink-muted">
                      {formatNumber(p.text_messages)} text messages
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-3 text-sm">
                    <StatusDot status={p.status} />
                    <span className="text-ink-muted">
                      {STATUS_TEXT[p.status]}
                    </span>
                    <span aria-hidden="true" className="text-ink-muted">
                      →
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      {others.length > 0 ? (
        <section aria-labelledby="others-heading">
          <h3 id="others-heading" className="text-sm font-medium">
            Not enough messages for a profile
          </h3>
          <p className="mt-1 text-sm text-ink-muted">
            Fewer than {state.min_text_messages} text messages each: too little
            to describe anyone fairly.
          </p>
          <p className="mt-3 text-sm leading-relaxed text-ink-muted">
            {others
              .map(
                (p) => `${p.display_name} (${formatNumber(p.text_messages)})`,
              )
              .join(" · ")}
          </p>
        </section>
      ) : null}
    </div>
  );
}

function StatusDot({ status }: { status: AnalysisStatus }) {
  const tone =
    status === "ready"
      ? "bg-ok"
      : status === "failed"
        ? "bg-error"
        : status === "queued" || status === "running"
          ? "bg-signal animate-pulse"
          : "bg-line";
  return <span aria-hidden="true" className={`size-2 rounded-full ${tone}`} />;
}
