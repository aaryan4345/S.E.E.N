"use client";

import { Evidence } from "@/components/map/evidence";
import type { EvidenceMessage, Observation } from "@/lib/api";

export type ObservationIndex = Record<string, Observation>;

/** "Why we think this": the verified observations behind a claim, each with its real messages. */
export function Because({
  ids,
  observations,
  evidence,
}: {
  ids: string[];
  observations: ObservationIndex;
  evidence: Record<string, EvidenceMessage>;
}) {
  const cited = [...new Set(ids)].map((id) => observations[id]).filter(Boolean);
  if (cited.length === 0) return null;
  return (
    <details className="group mt-1.5">
      <summary className="cursor-pointer list-none text-xs text-ink-muted underline-offset-4 hover:text-ink hover:underline">
        <span className="group-open:hidden">Why we think this</span>
        <span className="hidden group-open:inline">Hide the evidence</span>
      </summary>
      <ul className="mt-2 space-y-3 border-l border-line pl-3">
        {cited.map((o) => (
          <li key={o.id}>
            <p className="text-sm font-medium">
              {o.title}
              {o.verdict === "WEAK_EVIDENCE" ? <WeakBadge /> : null}
            </p>
            <p className="text-sm text-ink-muted">{o.observation}</p>
            <Evidence ids={o.message_ids} evidence={evidence} />
          </li>
        ))}
      </ul>
    </details>
  );
}

export function WeakBadge() {
  return (
    <span className="ml-2 rounded-full border border-warn/50 px-2 py-0.5 align-middle text-[11px] font-normal text-warn">
      Weak evidence
    </span>
  );
}

export function Label({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded-full border border-line px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-muted">
      {children}
    </span>
  );
}
