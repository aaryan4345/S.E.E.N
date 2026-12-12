"use client";

import { useChat } from "@/components/chats/chat-context";
import type { ChatAnalytics } from "@/lib/api";
import { formatNumber } from "@/lib/format";

export function PhraseSection({ stats }: { stats: ChatAnalytics }) {
  const { nameOf } = useChat();
  const signatures = Object.entries(stats.signature_phrases).filter(([, list]) => list.length > 0);
  if (stats.recurring_phrases.length === 0) {
    return (
      <section aria-labelledby="phrases-heading">
        <h3 id="phrases-heading" className="font-display text-xl font-medium">
          Recurring phrases
        </h3>
        <p className="mt-2 text-sm text-ink-muted">
          No phrase of two to four words was used in three or more messages on different days.
        </p>
      </section>
    );
  }
  return (
    <section aria-labelledby="phrases-heading" className="grid gap-12 lg:grid-cols-12">
      <div className="lg:col-span-7">
        <h3 id="phrases-heading" className="font-display text-xl font-medium">
          Recurring phrases
        </h3>
        <p className="mt-1 text-sm text-ink-muted">
          Two to four words used in at least three messages, on at least two different days. Counted
          in lower case, ignoring punctuation, links and @mentions.
        </p>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-ink text-left text-xs text-ink-muted">
                <th scope="col" className="py-2 pr-4 font-normal">
                  Phrase
                </th>
                <th scope="col" className="px-2 py-2 text-right font-normal">
                  Messages
                </th>
                <th scope="col" className="px-2 py-2 text-right font-normal">
                  Days
                </th>
                <th scope="col" className="py-2 pl-2 text-left font-normal">
                  Used most by
                </th>
              </tr>
            </thead>
            <tbody>
              {stats.recurring_phrases.map((p) => (
                <tr key={p.phrase} className="border-b border-line">
                  <td className="py-2 pr-4">“{p.phrase}”</td>
                  <td className="px-2 py-2 text-right font-mono text-xs tabular-nums">{formatNumber(p.messages)}</td>
                  <td className="px-2 py-2 text-right font-mono text-xs tabular-nums">
                    {formatNumber(p.distinct_days)}
                  </td>
                  <td className="py-2 pl-2 text-ink-muted">
                    {nameOf(p.top_participant)} ({Math.round(p.top_share * 100)}%)
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="lg:col-span-5">
        <h3 className="font-display text-xl font-medium">Signature phrases</h3>
        <p className="mt-1 text-sm text-ink-muted">
          Recurring phrases where one person wrote at least 60% of the uses.
        </p>
        {signatures.length === 0 ? (
          <p className="mt-4 text-sm text-ink-muted">No phrase belongs mostly to one person.</p>
        ) : (
          <dl className="mt-4 space-y-4">
            {signatures.map(([pid, list]) => (
              <div key={pid} className="pop-soft border-t border-line pt-3">
                <dt className="text-sm font-medium">{nameOf(pid)}</dt>
                <dd className="mt-1 text-sm text-ink-muted">
                  {list.map((p) => `“${p.phrase}” ×${p.messages}`).join(" · ")}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </section>
  );
}
