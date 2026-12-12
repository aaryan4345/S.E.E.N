"use client";

import { useChat } from "@/components/chats/chat-context";
import type { ChatAnalytics } from "@/lib/api";
import { formatNumber } from "@/lib/format";

function replyTime(minutes: number | null): string {
  if (minutes === null) return "—";
  if (minutes < 1) return "under 1 min";
  if (minutes < 60) return `${Math.round(minutes)} min`;
  return `${Math.round((minutes / 60) * 10) / 10} h`;
}

const hour = (h: number | null) => (h === null ? "—" : `${String(h).padStart(2, "0")}:00`);

export function HabitsTable({ stats }: { stats: ChatAnalytics }) {
  const { nameOf } = useChat();
  const people = [...stats.participants].sort((a, b) => b.messages - a.messages);
  const columns: { label: string; render: (p: ChatAnalytics["participants"][number]) => string }[] = [
    { label: "Words per message", render: (p) => formatNumber(p.avg_words) },
    { label: "Questions", render: (p) => formatNumber(p.questions) },
    { label: "Media", render: (p) => formatNumber(p.media) },
    { label: "Emoji", render: (p) => formatNumber(p.emoji) },
    { label: "Started conversations", render: (p) => formatNumber(p.conversations_started) },
    { label: "Typical reply time", render: (p) => replyTime(p.median_reply_minutes) },
    { label: "Busiest hour", render: (p) => hour(p.busiest_hour) },
  ];
  return (
    <section aria-labelledby="habits-heading">
      <h3 id="habits-heading" className="font-display text-xl font-medium">
        Writing habits
      </h3>
      <p className="mt-1 text-sm text-ink-muted">
        Typical reply time is the median gap when answering someone else; it’s shown once a person has
        replied at least three times.
      </p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead>
            <tr className="border-b border-ink text-left text-xs text-ink-muted">
              <th scope="col" className="py-2 pr-4 font-normal">
                Person
              </th>
              {columns.map((c) => (
                <th key={c.label} scope="col" className="px-2 py-2 text-right font-normal">
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {people.map((p) => (
              <tr key={p.id} className="border-b border-line">
                <th scope="row" className="max-w-48 truncate py-2.5 pr-4 text-left font-normal">
                  {nameOf(p.id)}
                </th>
                {columns.map((c) => (
                  <td key={c.label} className="px-2 py-2.5 text-right font-mono text-xs tabular-nums">
                    {c.render(p)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
