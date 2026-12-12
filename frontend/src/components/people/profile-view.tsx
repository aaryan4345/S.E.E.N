"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { AnalysisProgress } from "@/components/map/analysis-progress";
import type { ObservationIndex } from "@/components/people/because";
import { CharacterMatches } from "@/components/people/character-matches";
import { ObservationsList } from "@/components/people/observations-list";
import {
  MeasuredStrip,
  ProfileBody,
  ProfileHeader,
} from "@/components/people/profile-report";
import { RoastsPanel } from "@/components/people/roasts-panel";
import { Button } from "@/components/ui/button";
import { ShareSafePrint } from "@/components/ui/share-safe-print";
import {
  ApiError,
  getProfile,
  regenerateRoasts,
  startProfile,
  type ProfileState,
  type RoastLevel,
} from "@/lib/api";

const POLL_MS = 2500;

type Load =
  | { kind: "loading" }
  | { kind: "ready"; state: ProfileState }
  | { kind: "error"; message: string };

const message = (error: unknown, fallback: string) =>
  error instanceof ApiError ? error.message : fallback;

export function ProfileView({ participantId }: { participantId: string }) {
  const { chatId, chat } = useChat();
  const [level, setLevel] = useState<RoastLevel>("high");
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [tick, setTick] = useState(0);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getProfile(chatId, participantId, level).then(
      (state) => !cancelled && setLoad({ kind: "ready", state }),
      (error: unknown) =>
        !cancelled &&
        setLoad({
          kind: "error",
          message: message(error, "This profile couldn't be loaded."),
        }),
    );
    return () => {
      cancelled = true;
    };
  }, [chatId, participantId, level, tick]);

  const active =
    load.kind === "ready" &&
    (load.state.status === "queued" || load.state.status === "running");
  useEffect(() => {
    if (!active) return;
    const timer = window.setTimeout(() => setTick((n) => n + 1), POLL_MS);
    return () => window.clearTimeout(timer);
  }, [active, load]);

  const act = useCallback(
    async (call: () => Promise<ProfileState>, fallback: string) => {
      setBusy(true);
      setActionError(null);
      try {
        setLoad({ kind: "ready", state: await call() });
      } catch (error) {
        setActionError(message(error, fallback));
      } finally {
        setBusy(false);
      }
    },
    [],
  );
  const start = () =>
    act(
      () => startProfile(chatId, participantId, level),
      "The analysis couldn't be started.",
    );
  const regenerate = () =>
    act(
      () => regenerateRoasts(chatId, participantId, level),
      "New roasts couldn't be started.",
    );

  const observations = useMemo<ObservationIndex>(
    () =>
      load.kind === "ready" && load.state.observations
        ? Object.fromEntries(load.state.observations.map((o) => [o.id, o]))
        : {},
    [load],
  );

  const back = (
    <Link
      href={`/chats/${chatId}/people`}
      className="text-sm text-ink-muted underline-offset-4 hover:text-ink hover:underline"
    >
      ← All people
    </Link>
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
      <div className="py-12">
        {back}
        <p className="mt-8 text-ink-muted">
          {load.message}{" "}
          <button
            type="button"
            className="text-signal underline underline-offset-4"
            onClick={() => setTick((n) => n + 1)}
          >
            Retry
          </button>
        </p>
      </div>
    );
  }

  const { state } = load;
  const { profile } = state;

  if (!profile) {
    return (
      <div className="space-y-8">
        {back}
        {active && state.job ? (
          <AnalysisProgress
            job={state.job}
            title={`Getting to know ${state.display_name}`}
            note="A profile takes several careful steps and usually around two minutes on Gemini's free tier."
          />
        ) : (
          <StartPanel
            state={state}
            chatId={chatId}
            busy={busy}
            error={actionError}
            onStart={start}
          />
        )}
      </div>
    );
  }

  const roastsWorking = active && state.job?.kind === "participant_roasts";
  const profileJobRunning = active && state.job?.kind === "participant_profile";
  const ctx = { observations, evidence: state.evidence };

  return (
    <div className="space-y-16">
      <div>
        {back}
        <div className="mt-6">
          <ProfileHeader name={state.display_name} profile={profile} />
        </div>
      </div>
      <ShareSafePrint />
      {state.measured ? <MeasuredStrip stats={state.measured} /> : null}
      <ProfileBody profile={profile} {...ctx} />
      {state.matches ? (
        <CharacterMatches matches={state.matches} {...ctx} />
      ) : null}
      <RoastsPanel
        roasts={state.roasts}
        level={level}
        onLevel={(next) => {
          setActionError(null);
          setLevel(next);
        }}
        onGenerate={start}
        onRegenerate={regenerate}
        busy={busy}
        working={roastsWorking || profileJobRunning}
        error={
          actionError ??
          (state.status === "failed"
            ? (state.job?.error_message ?? null)
            : null)
        }
        {...ctx}
      />
      {state.observations ? (
        <ObservationsList
          observations={state.observations}
          evidence={state.evidence}
          dropped={state.observations_dropped}
          adjustments={state.frequency_adjustments}
        />
      ) : null}
      <p className="border-t border-line pt-6 text-xs leading-relaxed text-ink-muted">
        This describes how {state.display_name} comes across in this one chat,
        as read by an AI from their messages. It is not a psychological
        assessment and can’t capture who anyone is outside the chat. Measured
        numbers are counted directly from the messages; everything else is
        interpretation or, where labelled, fiction.
      </p>
    </div>
  );
}

function StartPanel({
  state,
  chatId,
  busy,
  error,
  onStart,
}: {
  state: ProfileState;
  chatId: string;
  busy: boolean;
  error: string | null;
  onStart: () => void;
}) {
  const blocked = state.unavailable_reason;
  return (
    <section aria-labelledby="start-heading" className="max-w-2xl">
      <h2 id="start-heading" className="font-display text-headline font-medium">
        {state.display_name}
      </h2>
      {blocked ? (
        <p className="mt-4 rounded-lg border border-line bg-paper-raised p-4 text-sm">
          {blocked}{" "}
          {blocked.startsWith("Build the conversation map") ? (
            <Link
              href={`/chats/${chatId}/story#map`}
              className="text-signal underline underline-offset-4"
            >
              Go to the conversation map
            </Link>
          ) : null}
        </p>
      ) : (
        <>
          <p className="mt-3 leading-relaxed text-ink-muted">
            The AI reads {state.display_name}’s messages with the conversation
            around them, notes specific behaviours with evidence, has a separate
            review step check each one against the messages, then writes the
            profile, fictional character matches and a roast from what held up.
          </p>
          {state.status === "failed" && state.job ? (
            <div
              role="alert"
              className="mt-6 rounded-lg border border-error/40 p-4 text-sm"
            >
              <p className="font-medium text-error">
                The last attempt didn’t finish.
              </p>
              <p className="mt-1 text-ink-muted">{state.job.error_message}</p>
              <p className="mt-1 text-ink-muted">
                Steps that already finished are reused when you try again.
              </p>
            </div>
          ) : null}
          <Button className="mt-6" onClick={onStart} disabled={busy}>
            {busy
              ? "Starting…"
              : state.status === "failed"
                ? "Try again"
                : `Build ${state.display_name}’s profile`}
          </Button>
          {error ? (
            <p role="alert" className="mt-3 text-sm text-error">
              {error}
            </p>
          ) : null}
        </>
      )}
    </section>
  );
}
