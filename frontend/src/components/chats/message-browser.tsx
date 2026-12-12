"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  ApiError,
  getMessages,
  MESSAGE_PAGE_SIZE,
  type ChatMessage,
  type Participant,
} from "@/lib/api";
import { formatDayTime, parseNaive } from "@/lib/format";

const PAGE_SIZE = MESSAGE_PAGE_SIZE;

const KIND_NOTES: Partial<Record<ChatMessage["kind"], string>> = {
  media: "Media",
  deleted: "Deleted",
  poll: "Poll",
  location: "Location",
  contact: "Contact",
  call: "Call",
};

type Props = { chatId: string; participants: Participant[] };

export function MessageBrowser({ chatId, participants }: Props) {
  const [filter, setFilter] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [nextAfter, setNextAfter] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const names = new Map(participants.map((p) => [p.id, p.display_name]));

  useEffect(() => {
    let cancelled = false;
    getMessages(chatId, { limit: PAGE_SIZE, participant: filter || null }).then(
      (page) => {
        if (cancelled) return;
        setMessages(page.items);
        setNextAfter(page.next_after);
        setLoading(false);
      },
      (cause: unknown) => {
        if (cancelled) return;
        setError(cause instanceof ApiError ? cause.message : "Messages couldn't be loaded.");
        setLoading(false);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [chatId, filter]);

  async function loadMore() {
    if (nextAfter === null) return;
    setLoading(true);
    setError(null);
    try {
      const page = await getMessages(chatId, {
        after: nextAfter,
        limit: PAGE_SIZE,
        participant: filter || null,
      });
      setMessages((current) => [...current, ...page.items]);
      setNextAfter(page.next_after);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Messages couldn't be loaded.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section aria-labelledby="messages-heading">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="messages-heading" className="font-display text-headline font-medium">
            Messages
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Exactly as read from the file, with the ID each one keeps for evidence later.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <span className="text-ink-muted">Show</span>
          <select
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value);
              setMessages([]);
              setLoading(true);
              setError(null);
            }}
            className="rounded-full border border-ink/25 bg-paper-raised px-3 py-1.5"
          >
            <option value="">Everyone</option>
            {participants.map((p) => (
              <option key={p.id} value={p.id}>
                {p.display_name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ol className="mt-4 border-t border-line" aria-busy={loading}>
        {messages.map((message) =>
          message.participant_id === null ? (
            <li key={message.id} className="border-b border-line py-2 text-center text-xs text-ink-muted">
              <span className="mr-2 font-mono text-ink-faint">{message.id}</span>
              {message.text}
            </li>
          ) : (
            <li key={message.id} className="grid gap-x-4 border-b border-line py-3 sm:grid-cols-[11rem_1fr]">
              <div className="flex items-baseline gap-2 sm:block">
                <p className="truncate text-sm font-medium">{names.get(message.participant_id)}</p>
                <p className="font-mono text-xs text-ink-muted">
                  {formatDayTime(parseNaive(message.sent_at))}
                  <span className="ml-2 text-ink-faint">{message.id}</span>
                </p>
              </div>
              <p className="mt-1 whitespace-pre-wrap break-words text-[0.95rem] leading-relaxed sm:mt-0">
                {KIND_NOTES[message.kind] && (
                  <span className="mr-2 rounded-full border border-line px-2 py-0.5 align-middle font-mono text-[0.7rem] uppercase tracking-wider text-ink-muted">
                    {KIND_NOTES[message.kind]}
                  </span>
                )}
                {message.text || <span className="text-ink-faint">(empty message)</span>}
                {message.is_edited && <span className="ml-2 text-xs text-ink-muted">(edited)</span>}
              </p>
            </li>
          ),
        )}
      </ol>

      <div className="mt-4 flex items-center gap-4" aria-live="polite">
        {error && (
          <p role="alert" className="text-sm text-error">
            {error}
          </p>
        )}
        {loading && messages.length === 0 && !error && <p className="text-sm text-ink-muted">Loading messages…</p>}
        {nextAfter !== null && (
          <Button variant="secondary" onClick={loadMore} disabled={loading}>
            {loading ? "Loading…" : error ? "Try again" : "Load more"}
          </Button>
        )}
      </div>
    </section>
  );
}
