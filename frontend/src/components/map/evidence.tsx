"use client";

import { useChat } from "@/components/chats/chat-context";
import type { EvidenceMessage } from "@/lib/api";
import { formatDayTime, parseNaive } from "@/lib/format";

/** The real messages behind a point, read from the database (never generated). */
export function Evidence({ ids, evidence }: { ids: string[]; evidence: Record<string, EvidenceMessage> }) {
  const { nameOf } = useChat();
  const messages = [...new Set(ids)].map((id) => evidence[id]).filter(Boolean);
  if (messages.length === 0) return null;
  const days = new Set(messages.map((m) => m.sent_at.slice(0, 10))).size;
  return (
    <details className="group mt-2">
      <summary className="cursor-pointer list-none text-xs text-ink-muted underline-offset-4 hover:text-ink hover:underline">
        <span className="group-open:hidden">Show</span>
        <span className="hidden group-open:inline">Hide</span> {messages.length}{" "}
        {messages.length === 1 ? "message" : "messages"}
        {days > 1 ? ` from ${days} days` : ""}
      </summary>
      <ol className="mt-2 space-y-2 border-l border-line pl-3">
        {messages
          .sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1)))
          .map((m) => (
            <li key={m.id} className="text-sm">
              <span className="font-medium">{nameOf(m.participant_id)}</span>{" "}
              <span className="font-mono text-[11px] text-ink-muted">
                {formatDayTime(parseNaive(m.sent_at))} · {m.id}
              </span>
              <p className="mt-0.5 whitespace-pre-wrap break-words text-ink-muted">{m.text}</p>
            </li>
          ))}
      </ol>
    </details>
  );
}

/** Recurring items cited only from one day get an honest label instead of being presented as habits. */
export function OneDayNote({ ids, evidence }: { ids: string[]; evidence: Record<string, EvidenceMessage> }) {
  const days = new Set(ids.map((id) => evidence[id]?.sent_at.slice(0, 10)).filter(Boolean)).size;
  if (days !== 1) return null;
  return <span className="ml-2 rounded-full border border-line px-2 py-0.5 text-[11px] text-ink-muted">Seen on one day</span>;
}
