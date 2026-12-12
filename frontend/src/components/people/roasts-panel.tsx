"use client";

import {
  Because,
  Label,
  type ObservationIndex,
} from "@/components/people/because";
import { Button } from "@/components/ui/button";
import type { EvidenceMessage, ProfileState, RoastLevel } from "@/lib/api";

const LEVELS: { value: RoastLevel; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
];

export function RoastsPanel({
  roasts,
  level,
  onLevel,
  onGenerate,
  onRegenerate,
  busy,
  working,
  error,
  observations,
  evidence,
}: {
  roasts: ProfileState["roasts"];
  level: RoastLevel;
  onLevel: (level: RoastLevel) => void;
  onGenerate: () => void;
  onRegenerate: () => void;
  busy: boolean;
  working: boolean;
  error: string | null;
  observations: ObservationIndex;
  evidence: Record<string, EvidenceMessage>;
}) {
  const removed = roasts
    ? Object.values(roasts.dropped).reduce((a, b) => a + b, 0)
    : 0;
  return (
    <section aria-labelledby="roasts-heading">
      <div className="flex flex-wrap items-center gap-3">
        <h3 id="roasts-heading" className="font-display text-2xl font-medium">
          The roast
        </h3>
        <Label>Comedy</Label>
      </div>
      <p className="mt-2 max-w-3xl text-sm text-ink-muted">
        Playful jabs at habits in the chat, never at who someone is. Each one is
        checked for fairness before it’s shown.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-4">
        <fieldset className="flex items-center gap-1 rounded-full border border-line p-1">
          <legend className="sr-only">Roast intensity</legend>
          {LEVELS.map((l) => (
            <label
              key={l.value}
              className={`cursor-pointer rounded-full px-3 py-1 text-sm has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ink ${
                level === l.value
                  ? "bg-ink text-paper"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              <input
                type="radio"
                name="roast-level"
                value={l.value}
                checked={level === l.value}
                onChange={() => onLevel(l.value)}
                className="sr-only"
              />
              {l.label}
            </label>
          ))}
        </fieldset>
        {roasts ? (
          <Button
            variant="secondary"
            onClick={onRegenerate}
            disabled={busy || working}
          >
            {working ? "Writing…" : "New roasts"}
          </Button>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="mt-3 text-sm text-error">
          {error}
        </p>
      ) : null}

      {working ? (
        <p className="mt-6 text-sm text-ink-muted" aria-live="polite">
          Writing and checking new roasts…
        </p>
      ) : roasts === null ? (
        <div className="mt-6 rounded-lg border border-line bg-paper-raised p-4">
          <p className="text-sm text-ink-muted">
            No roasts at this intensity yet. The profile is reused; only the
            roasts are written.
          </p>
          <Button className="mt-3" onClick={onGenerate} disabled={busy}>
            Write {level} roasts
          </Button>
        </div>
      ) : roasts.items.length === 0 ? (
        <p className="mt-6 text-sm text-ink-muted">
          Every roast in this set was removed by the fairness check. Try “New
          roasts”.
        </p>
      ) : (
        <ol className="mt-6 space-y-5">
          {roasts.items.map((r) => (
            <li key={r.id} className="pop-soft max-w-3xl border-l-2 border-signal pl-4">
              <p className="font-display text-xl leading-snug">{r.text}</p>
              <Because
                ids={r.observation_ids}
                observations={observations}
                evidence={evidence}
              />
            </li>
          ))}
        </ol>
      )}
      {roasts && removed > 0 ? (
        <p className="mt-4 text-xs text-ink-muted">
          {removed} {removed === 1 ? "roast was" : "roasts were"} held back by
          the fairness check.
        </p>
      ) : null}
    </section>
  );
}
