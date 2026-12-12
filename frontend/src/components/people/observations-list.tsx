"use client";

import { Label, WeakBadge } from "@/components/people/because";
import { Evidence } from "@/components/map/evidence";
import type {
  EvidenceMessage,
  Observation,
  ObservationCategory,
} from "@/lib/api";

const CATEGORY_LABELS: Record<ObservationCategory, string> = {
  communication_fingerprint: "How they write",
  humour_mechanics: "Humour",
  conversation_habits: "Conversation habits",
  topic_behaviour: "Topics",
  argument_patterns: "Disagreements",
  interaction_patterns: "With others",
  contradictions: "Contradictions",
  signature_behaviours: "Signature moves",
  group_contribution: "What they add",
  temporal_changes: "Over time",
};
const FREQUENCY: Record<Observation["frequency"], string> = {
  one_off: "Happened once",
  occasional: "Now and then",
  recurring: "Recurring",
  constant: "Constant",
};

export function ObservationsList({
  observations,
  evidence,
  dropped,
  adjustments,
}: {
  observations: Observation[];
  evidence: Record<string, EvidenceMessage>;
  dropped: Record<string, number>;
  adjustments: number;
}) {
  const removed = Object.values(dropped).reduce((a, b) => a + b, 0);
  return (
    // Collapsed: every section above already links to the observations it rests on, so the full
    // list is here for anyone who wants to audit the whole profile, not to be read again.
    <details aria-labelledby="observed-heading" className="group">
      <summary className="flex cursor-pointer list-none flex-wrap items-center gap-3">
        <h3 id="observed-heading" className="font-display text-2xl font-medium">
          Observed behaviour
        </h3>
        <Label>Observed, with evidence</Label>
        <span className="text-sm text-ink-muted underline-offset-4 group-hover:underline">
          <span className="group-open:hidden">
            Show all {observations.length}
          </span>
          <span className="hidden group-open:inline">Hide</span>
        </span>
      </summary>
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-muted">
        The patterns the profile is built from. Each was checked against the
        messages it cites by a separate review step
        {removed > 0
          ? `; ${removed} ${removed === 1 ? "observation was" : "observations were"} removed because the messages didn’t support ${removed === 1 ? "it" : "them"}`
          : ""}
        {adjustments > 0
          ? `, and ${adjustments} “habits” seen on only one day were relabelled as occasional`
          : ""}
        .
      </p>
      <ul className="mt-6 grid gap-x-12 gap-y-8 lg:grid-cols-2">
        {observations.map((o) => (
          <li key={o.id} className="pop-soft border-t border-line pt-3">
            <p className="text-xs text-ink-muted">
              {CATEGORY_LABELS[o.category]} · {FREQUENCY[o.frequency]} ·{" "}
              {o.evidence_strength} evidence
            </p>
            <h4 className="mt-1 font-medium">
              {o.title}
              {o.verdict === "WEAK_EVIDENCE" ? <WeakBadge /> : null}
            </h4>
            <p className="mt-1 text-sm leading-relaxed">{o.observation}</p>
            <p className="mt-1 text-sm leading-relaxed text-ink-muted">
              {o.explanation}
            </p>
            <p className="mt-2 text-sm leading-relaxed text-ink-muted">
              <span className="font-medium text-ink">Another reading: </span>
              {o.alternative_interpretation}
            </p>
            <Evidence ids={o.message_ids} evidence={evidence} />
          </li>
        ))}
      </ul>
    </details>
  );
}
