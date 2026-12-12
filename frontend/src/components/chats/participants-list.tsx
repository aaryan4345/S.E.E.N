import type { Participant } from "@/lib/api";
import { formatNumber, initials } from "@/lib/format";

export function ParticipantsList({
  participants,
  totalMessages,
}: {
  participants: Participant[];
  totalMessages: number;
}) {
  const max = Math.max(...participants.map((p) => p.message_count), 1);
  return (
    <section aria-labelledby="participants-heading">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="participants-heading" className="font-display text-headline font-medium">
          Who&apos;s in it
        </h2>
        <span className="font-mono text-xs uppercase tracking-[0.14em] text-ink-muted">
          {participants.length} {participants.length === 1 ? "person" : "people"}
        </span>
      </div>
      <ol className="mt-4">
        {participants.map((participant) => {
          const share = totalMessages ? participant.message_count / totalMessages : 0;
          return (
            <li
              key={participant.id}
              className="grid grid-cols-[2.5rem_1fr_auto] items-center gap-x-4 border-t border-line py-3"
            >
              <span
                aria-hidden
                className="flex size-10 items-center justify-center rounded-full bg-ink/[0.07] font-display text-sm font-semibold"
              >
                {initials(participant.display_name)}
              </span>
              <div className="min-w-0">
                <p className="truncate font-medium" title={participant.display_name}>
                  {participant.display_name}
                </p>
                <div className="mt-1.5 h-1 rounded-full bg-line" aria-hidden>
                  <div
                    className="h-full rounded-full bg-[image:var(--story)]"
                    style={{ width: `${(participant.message_count / max) * 100}%` }}
                  />
                </div>
              </div>
              <p className="text-right font-mono text-sm tabular-nums">
                {formatNumber(participant.message_count)}
                <span className="ml-2 text-ink-muted">{Math.round(share * 100)}%</span>
              </p>
            </li>
          );
        })}
      </ol>
      <p className="mt-3 text-xs text-ink-muted">
        Counts measure how much each person wrote, nothing more. They say nothing about anyone&apos;s
        importance in the group.
      </p>
    </section>
  );
}
