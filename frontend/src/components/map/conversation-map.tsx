"use client";

import { useCallback, useEffect, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { AnalysisProgress } from "@/components/map/analysis-progress";
import { ConsentPanel } from "@/components/map/consent-panel";
import { MapResult } from "@/components/map/map-result";
import { ApiError, getIntelligence, startIntelligence, type IntelligenceState } from "@/lib/api";

const POLL_MS = 2000;

type Load = { kind: "loading" } | { kind: "ready"; state: IntelligenceState } | { kind: "error"; message: string };

export function ConversationMap() {
  const { chatId, chat } = useChat();
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const status = load.kind === "ready" ? load.state.status : null;

  useEffect(() => {
    let cancelled = false;
    getIntelligence(chatId).then(
      (state) => !cancelled && setLoad({ kind: "ready", state }),
      (error: unknown) =>
        !cancelled &&
        setLoad({
          kind: "error",
          message: error instanceof ApiError ? error.message : "The conversation map couldn't be loaded.",
        }),
    );
    return () => {
      cancelled = true;
    };
  }, [chatId, attempt]);

  // Poll while a job is queued or running; the job keeps going if the page is closed.
  useEffect(() => {
    if (status !== "queued" && status !== "running") return;
    const timer = window.setTimeout(() => setAttempt((n) => n + 1), POLL_MS);
    return () => window.clearTimeout(timer);
  }, [status, load]);

  const start = useCallback(
    async (consent: boolean) => {
      setStarting(true);
      setStartError(null);
      try {
        const state = await startIntelligence(chatId, consent);
        setLoad({ kind: "ready", state });
      } catch (error) {
        setStartError(error instanceof ApiError ? error.message : "The analysis couldn't be started.");
      } finally {
        setStarting(false);
      }
    },
    [chatId],
  );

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
          onClick={() => {
            setLoad({ kind: "loading" });
            setAttempt((n) => n + 1);
          }}
        >
          Retry
        </button>
      </p>
    );
  }

  const { state } = load;
  if (state.status === "ready" && state.result) return <MapResult result={state.result} />;
  if (!state.ai_available) {
    return (
      <Intro>
        <p className="mt-4 rounded-lg border border-line bg-paper-raised p-4 text-sm text-ink-muted">
          AI analysis isn’t set up on this server, so the conversation map can’t be built. The statistics
          tab works without it.
        </p>
      </Intro>
    );
  }
  if ((state.status === "queued" || state.status === "running") && state.job) {
    return <AnalysisProgress job={state.job} />;
  }
  return (
    <Intro>
      {state.status === "failed" && state.job ? (
        <div role="alert" className="mt-6 rounded-lg border border-error/40 p-4 text-sm">
          <p className="font-medium text-error">The last attempt didn’t finish.</p>
          <p className="mt-1 text-ink-muted">{state.job.error_message}</p>
        </div>
      ) : null}
      <ConsentPanel
        needsConsent={state.ai_consent_at === null}
        retry={state.status === "failed"}
        busy={starting}
        error={startError}
        onStart={start}
      />
    </Intro>
  );
}

function Intro({ children }: { children: React.ReactNode }) {
  return (
    <section aria-labelledby="map-heading" className="max-w-2xl">
      <h2 id="map-heading" className="font-display text-headline font-medium">
        Conversation map
      </h2>
      <p className="mt-3 leading-relaxed text-ink-muted">
        The AI reads the whole chat and maps its topics, running jokes, nicknames, memorable moments and
        phases, linking every point to the messages behind it. Later features (personality reports, the
        group profile, your fictional universe) build on this map.
      </p>
      {children}
    </section>
  );
}
