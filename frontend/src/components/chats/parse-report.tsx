import type { ChatDetail, MessageKind } from "@/lib/api";
import { formatNumber } from "@/lib/format";

const KIND_LABELS: Record<MessageKind, string> = {
  text: "Text messages",
  media: "Media placeholders",
  deleted: "Deleted messages",
  poll: "Polls",
  location: "Locations",
  contact: "Contact cards",
  call: "Calls",
  system: "Group notifications",
};

const ORDER: MessageKind[] = ["text", "media", "deleted", "poll", "location", "contact", "call", "system"];

export function ParseReport({ chat }: { chat: ChatDetail }) {
  const rows = ORDER.filter((kind) => (chat.kind_counts[kind] ?? 0) > 0);
  return (
    <section aria-labelledby="parse-heading">
      <h2 id="parse-heading" className="font-display text-headline font-medium">
        What we read
      </h2>
      <dl className="mt-4">
        {rows.map((kind) => (
          <div key={kind} className="flex justify-between border-t border-line py-2 text-sm">
            <dt className="text-ink-muted">{KIND_LABELS[kind]}</dt>
            <dd className="font-mono tabular-nums">{formatNumber(chat.kind_counts[kind] ?? 0)}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs text-ink-muted">
        Media files aren&apos;t included in text exports; only their placeholders are. Notifications
        (joins, name changes) are never counted as anyone&apos;s messages.
      </p>
      {chat.warnings.length > 0 && (
        <div className="mt-5 border-l-2 border-warn pl-4">
          <h3 className="text-sm font-medium">Notes from reading this file</h3>
          <ul className="mt-1 space-y-1 text-sm text-ink-muted">
            {chat.warnings.map((warning) => (
              <li key={warning.code}>
                {warning.message}
                {warning.count > 1 && ` (${formatNumber(warning.count)} lines)`}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
