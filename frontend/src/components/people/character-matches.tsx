"use client";

import {
  Because,
  Label,
  type ObservationIndex,
} from "@/components/people/because";
import type { CharacterMatch, EvidenceMessage } from "@/lib/api";

const SLOT_LABELS: Record<CharacterMatch["slot"], string> = {
  best: "Best match",
  second: "Runner-up",
  funniest: "Funniest match",
  villain: "Villain version",
  contrast: "Least like them",
};
const FIT_LABELS: Record<CharacterMatch["fit"], string> = {
  uncanny: "Uncanny fit",
  strong: "Strong fit",
  partial: "Partial fit",
  opposite: "Opposites",
};

export function CharacterMatches({
  matches,
  observations,
  evidence,
}: {
  matches: CharacterMatch[];
  observations: ObservationIndex;
  evidence: Record<string, EvidenceMessage>;
}) {
  const [best, ...rest] = matches;
  return (
    <section aria-labelledby="matches-heading">
      <div className="flex flex-wrap items-center gap-3">
        <h3 id="matches-heading" className="font-display text-2xl font-medium">
          If they were a fictional character
        </h3>
        <Label>Fiction · for fun</Label>
      </div>
      <p className="mt-2 max-w-3xl text-sm text-ink-muted">
        Matched on how they behave in the chat, from a fixed list of well-known
        characters. Entertainment, not science.
      </p>
      {best ? (
        <MatchCard
          match={best}
          featured
          observations={observations}
          evidence={evidence}
        />
      ) : null}
      <ul className="mt-6 grid gap-6 md:grid-cols-2">
        {rest.map((m) => (
          <li key={m.slot}>
            <MatchCard
              match={m}
              observations={observations}
              evidence={evidence}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}

function MatchCard({
  match,
  featured = false,
  observations,
  evidence,
}: {
  match: CharacterMatch;
  featured?: boolean;
  observations: ObservationIndex;
  evidence: Record<string, EvidenceMessage>;
}) {
  return (
    <article
      className={`pop border border-line bg-paper-raised p-5 shadow-[var(--shadow-card)] ${featured ? "mt-6" : "h-full"}`}
    >
      <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-muted">
        {SLOT_LABELS[match.slot]} · {FIT_LABELS[match.fit]}
      </p>
      <h4
        className={`mt-2 font-display font-medium ${featured ? "text-3xl" : "text-xl"}`}
      >
        {match.character.name}
      </h4>
      <p className="text-sm text-ink-muted">{match.character.work}</p>
      <p className="mt-3 font-medium">{match.headline}</p>
      <div
        className={
          featured ? "mt-3 grid gap-6 md:grid-cols-2" : "mt-3 space-y-3"
        }
      >
        <div>
          <p className="text-xs uppercase tracking-wide text-ink-muted">
            Alike
          </p>
          <ul className="mt-1 space-y-2">
            {match.similarities.map((c, i) => (
              <li key={i} className="text-sm leading-relaxed">
                {c.text}
                <Because
                  ids={c.observation_ids}
                  observations={observations}
                  evidence={evidence}
                />
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide text-ink-muted">
            Different
          </p>
          <ul className="mt-1 space-y-2">
            {match.differences.map((c, i) => (
              <li key={i} className="text-sm leading-relaxed text-ink-muted">
                {c.text}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </article>
  );
}
