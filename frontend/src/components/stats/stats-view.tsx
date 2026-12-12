"use client";

import { useEffect, useState } from "react";
import { BarList } from "@/components/charts/bar-list";
import { ColumnChart, type Column } from "@/components/charts/column-chart";
import { StatTile } from "@/components/charts/stat-tile";
import { useChat } from "@/components/chats/chat-context";
import { HabitsTable } from "@/components/stats/habits-table";
import { PhraseSection } from "@/components/stats/phrase-section";
import { ApiError, getStats, isStatsPending, type ChatAnalytics } from "@/lib/api";
import { formatDay, formatNumber, parseNaive, pluralise } from "@/lib/format";

type State =
  | { kind: "loading" }
  | { kind: "computing"; messageCount: number }
  | { kind: "ready"; stats: ChatAnalytics }
  | { kind: "error"; message: string };

const POLL_MS = 2000;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function StatsView() {
  const { chatId, chat } = useChat();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    const load = () => {
      getStats(chatId).then(
        (result) => {
          if (cancelled) return;
          if (isStatsPending(result)) {
            setState({ kind: "computing", messageCount: result.message_count });
            timer = window.setTimeout(load, POLL_MS);
          } else {
            setState({ kind: "ready", stats: result });
          }
        },
        (error: unknown) => {
          if (cancelled) return;
          setState({
            kind: "error",
            message: error instanceof ApiError ? error.message : "The statistics couldn't be loaded.",
          });
        },
      );
    };
    load();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [chatId, attempt]);

  // Statistics live on the Overview below other sections and load after the page, so the
  // browser's own jump to #statistics (from the old Statistics address or a link) happens too
  // early. Jump once they have rendered.
  const ready = state.kind === "ready";
  useEffect(() => {
    if (ready && window.location.hash === "#statistics") {
      document.getElementById("statistics")?.scrollIntoView();
    }
  }, [ready]);

  if (state.kind === "loading" || (state.kind === "ready" && !chat)) {
    return (
      <p className="py-16 text-center text-ink-muted" aria-busy="true">
        Counting messages, hours and emoji…
      </p>
    );
  }
  if (state.kind === "computing") {
    return (
      <p role="status" className="py-16 text-center text-ink-muted" aria-busy="true">
        Measuring {formatNumber(state.messageCount)} messages. Large chats take up to a minute; this
        page updates by itself.
      </p>
    );
  }
  if (state.kind === "error") {
    return (
      <p className="py-16 text-center text-ink-muted">
        {state.message}{" "}
        <button
          type="button"
          className="text-signal underline underline-offset-4"
          onClick={() => {
            setState({ kind: "loading" });
            setAttempt((n) => n + 1);
          }}
        >
          Retry
        </button>
      </p>
    );
  }
  return <StatsBody stats={state.stats} />;
}

function monthColumns(stats: ChatAnalytics): Column[] {
  const n = stats.by_month.length;
  const every = n <= 12 ? 1 : n <= 24 ? 3 : n <= 60 ? 6 : 12;
  return stats.by_month.map((m, i) => {
    const [year, month] = m.month.split("-").map(Number);
    const label = `${MONTHS[month - 1]} ${year}`;
    const showTick = i % every === 0;
    return {
      key: m.month,
      label,
      tick: showTick ? (every >= 12 || month === 1 || i === 0 ? `${MONTHS[month - 1]} ’${String(year).slice(2)}` : MONTHS[month - 1]) : undefined,
      value: m.total,
    };
  });
}

function StatsBody({ stats }: { stats: ChatAnalytics }) {
  const { nameOf } = useChat();
  const t = stats.totals;
  const people = [...stats.participants].sort((a, b) => b.messages - a.messages);

  return (
    <div className="space-y-16">
      <section aria-labelledby="totals-heading">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="totals-heading" className="font-display text-2xl font-medium">
            The chat in numbers
          </h2>
          <MeasuredBadge />
        </div>
        <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-6 sm:grid-cols-3 lg:grid-cols-5">
          <StatTile label="Messages" value={formatNumber(t.participant_messages)} note={`${formatNumber(t.words)} words`} />
          <StatTile label="Active days" value={formatNumber(t.active_days)} note={`of ${pluralise(t.span_days, "day")}`} />
          <StatTile label="Per active day" value={formatNumber(t.messages_per_active_day)} note="messages on average" />
          <StatTile
            label="Conversations"
            value={formatNumber(t.conversations)}
            note={`separated by ${stats.conversation_gap_minutes}+ min of silence`}
          />
          <StatTile label="Longest streak" value={pluralise(t.longest_daily_streak, "day")} note="in a row with messages" />
        </dl>
      </section>

      <ColumnChart
        title="Activity by month"
        labelHeading="Month"
        note="Messages per calendar month. The busiest month is highlighted."
        data={monthColumns(stats)}
        unit={["message", "messages"]}
      />

      <div className="grid gap-12 lg:grid-cols-2">
        <ColumnChart
          title="Time of day"
          labelHeading="Hour"
          note="When messages are sent, in the time zone of the phone that exported the chat."
          data={stats.by_hour.map((v, h) => ({
            key: String(h),
            label: `${String(h).padStart(2, "0")}:00–${String(h).padStart(2, "0")}:59`,
            tick: h % 6 === 0 ? `${String(h).padStart(2, "0")}:00` : undefined,
            value: v,
          }))}
          unit={["message", "messages"]}
          height={150}
        />
        <ColumnChart
          title="Day of the week"
          labelHeading="Day"
          data={stats.by_weekday.map((v, d) => ({
            key: WEEKDAYS[d],
            label: WEEKDAYS[d],
            tick: WEEKDAYS[d].slice(0, 3),
            value: v,
          }))}
          unit={["message", "messages"]}
          height={150}
        />
      </div>

      <section aria-labelledby="who-heading">
        <h3 id="who-heading" className="font-display text-xl font-medium">
          Who writes how much
        </h3>
        <p className="mt-1 text-sm text-ink-muted">
          Message counts measure volume only. They say nothing about anyone’s importance in the group.
        </p>
        <div className="mt-4">
          <BarList
            unit="Messages"
            rows={people.map((p) => ({
              key: p.id,
              label: nameOf(p.id),
              value: p.messages,
              detail: `${Math.round(p.share * 1000) / 10}% of messages`,
            }))}
          />
        </div>
      </section>

      <HabitsTable stats={stats} />

      {stats.top_emoji.length > 0 ? (
        <section aria-labelledby="emoji-heading">
          <h3 id="emoji-heading" className="font-display text-xl font-medium">
            Most used emoji
          </h3>
          <ol className="mt-4 grid grid-cols-3 gap-3 sm:grid-cols-5 lg:grid-cols-8">
            {stats.top_emoji.map((e, i) => (
              <li key={e.emoji} className="pop border border-line bg-paper-raised shadow-[var(--shadow-card)] px-3 py-2.5 text-center">
                <span className="sr-only">Rank {i + 1}: </span>
                <span className="block text-2xl leading-none" aria-hidden="true">
                  {e.emoji}
                </span>
                <span className="mt-1.5 block font-mono text-xs tabular-nums text-ink-muted">
                  {formatNumber(e.count)}
                </span>
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      <PhraseSection stats={stats} />

      <section aria-labelledby="moments-heading">
        <h3 id="moments-heading" className="font-display text-xl font-medium">
          Measured moments
        </h3>
        <dl className="mt-4 grid gap-6 sm:grid-cols-3">
          {stats.busiest_day ? (
            <StatTile
              label="Busiest day"
              value={formatDay(parseNaive(`${stats.busiest_day.day}T00:00:00`))}
              note={pluralise(stats.busiest_day.count, "message")}
            />
          ) : null}
          {stats.longest_conversation ? (
            <StatTile
              label="Longest conversation"
              value={pluralise(stats.longest_conversation.messages, "message")}
              note={`${formatDay(parseNaive(stats.longest_conversation.start_at))} · ${pluralise(
                stats.longest_conversation.participants,
                "person",
                "people",
              )} · messages ${stats.longest_conversation.start_id}–${stats.longest_conversation.end_id}`}
            />
          ) : null}
          {stats.longest_silences[0] ? (
            <StatTile
              label="Longest silence"
              value={pluralise(stats.longest_silences[0].days, "day")}
              note={`from ${formatDay(parseNaive(stats.longest_silences[0].start_at))}`}
            />
          ) : null}
        </dl>
      </section>

      <p className="border-t border-line pt-6 text-xs leading-relaxed text-ink-muted">
        Everything on this tab is counted directly from the chat’s messages: no AI is involved. Words, emoji and phrases come from text messages only (not media,
        deleted messages or WhatsApp notifications). A reply is a message right after someone else’s within
        the same conversation.
      </p>
    </div>
  );
}

export function MeasuredBadge() {
  return (
    <span className="rounded-full border border-line px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-muted">
      Measured
    </span>
  );
}
