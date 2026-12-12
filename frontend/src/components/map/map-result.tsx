"use client";

import { useChat } from "@/components/chats/chat-context";
import { Evidence, OneDayNote } from "@/components/map/evidence";
import type { IntelligenceState } from "@/lib/api";
import { formatDay, parseNaive } from "@/lib/format";
import { ShareSafePrint } from "@/components/ui/share-safe-print";

type Result = NonNullable<IntelligenceState["result"]>;

export function MapResult({ result }: { result: Result }) {
  const { nameOf } = useChat();
  const { data, evidence } = result;
  const dateOf = (id: string) => (evidence[id] ? formatDay(parseNaive(evidence[id].sent_at)) : id);

  return (
    <div className="space-y-14">
      <header className="max-w-3xl">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-display text-headline font-medium">Conversation map</h2>
          <span className="rounded-full border border-signal/50 px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-muted">
            AI interpretation
          </span>
        </div>
        <p className="mt-4 text-lg leading-relaxed">{data.overview}</p>
        <p className="mt-3 text-sm text-ink-muted">
          An AI reading of patterns in the chat. Every point links to the real messages behind it; open them to
          judge for yourself.
        </p>
      </header>

      <ShareSafePrint />

      {data.periods.length > 0 ? (
        <Section title="Phases of the chat">
          <ol className="space-y-5 border-l border-ink pl-5">
            {data.periods.map((p) => (
              <li key={`${p.start_message_id}-${p.label}`}>
                <p className="font-mono text-xs text-ink-muted">
                  {dateOf(p.start_message_id)} – {dateOf(p.end_message_id)}
                </p>
                <h4 className="mt-1 font-medium">{p.label}</h4>
                <p className="mt-1 text-sm leading-relaxed text-ink-muted">{p.description}</p>
                <Evidence ids={[p.start_message_id, p.end_message_id]} evidence={evidence} />
              </li>
            ))}
          </ol>
        </Section>
      ) : null}

      <Grid>
        <ItemSection
          title="Running jokes"
          empty="No running jokes stood out."
          items={data.running_jokes.map((j) => ({
            key: j.title,
            title: j.title,
            meta: `First seen ${dateOf(j.origin_message_id)}`,
            body: j.description,
            ids: [j.origin_message_id, ...j.message_ids],
            recurring: true,
          }))}
          evidence={evidence}
        />
        <ItemSection
          title="Topics"
          empty="No clear topics."
          items={data.topics.map((t) => ({ key: t.label, title: t.label, body: t.description, ids: t.message_ids }))}
          evidence={evidence}
        />
        <ItemSection
          title="Memorable moments"
          empty="No single incidents stood out."
          items={data.incidents.map((i) => ({
            key: i.title,
            title: i.title,
            meta: dateOf(i.message_ids[0]),
            body: i.description,
            ids: i.message_ids,
          }))}
          evidence={evidence}
        />
        <ItemSection
          title="Nicknames"
          empty="No nicknames found."
          items={data.nicknames.map((n) => ({
            key: n.nickname,
            title: `“${n.nickname}”`,
            meta: n.participant_id ? `for ${nameOf(n.participant_id)}` : "for someone outside the chat",
            body: n.description,
            ids: n.message_ids,
          }))}
          evidence={evidence}
        />
        <ItemSection
          title="Shared references"
          empty="No recurring references."
          items={data.references.map((r) => ({ key: r.name, title: r.name, body: r.description, ids: r.message_ids }))}
          evidence={evidence}
        />
        <ItemSection
          title="Traditions"
          empty="No traditions or rituals found."
          items={data.traditions.map((t) => ({
            key: t.title,
            title: t.title,
            body: t.description,
            ids: t.message_ids,
            recurring: true,
          }))}
          evidence={evidence}
        />
      </Grid>

      {data.interaction_patterns.length > 0 ? (
        <Section title="How people interact">
          <ul className="grid gap-6 md:grid-cols-2">
            {data.interaction_patterns.map((p, i) => (
              <li key={i} className="pop-soft border-t border-line pt-3">
                <p className="text-xs text-ink-muted">{p.participant_ids.map((id) => nameOf(id)).join(", ")}</p>
                <p className="mt-1 text-sm leading-relaxed">{p.description}</p>
                <Evidence ids={p.message_ids} evidence={evidence} />
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {data.uncertainties.length > 0 ? (
        <Section title="What the AI wasn’t sure about">
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-muted">
            {data.uncertainties.map((u) => (
              <li key={u}>{u}</li>
            ))}
          </ul>
        </Section>
      ) : null}

      <p className="border-t border-line pt-6 font-mono text-[11px] leading-relaxed text-ink-muted">
        Generated {formatDay(new Date(result.created_at))} · {result.model_id} · {result.prompt_version}
        {result.parts > 1 ? ` · read in ${result.parts} parts` : ""}. Message IDs were checked against the chat
        before saving.
      </p>
    </div>
  );
}

type Item = { key: string; title: string; meta?: string; body: string; ids: string[]; recurring?: boolean };

function ItemSection({
  title,
  empty,
  items,
  evidence,
}: {
  title: string;
  empty: string;
  items: Item[];
  evidence: Result["evidence"];
}) {
  return (
    <Section title={title}>
      {items.length === 0 ? (
        <p className="text-sm text-ink-muted">{empty}</p>
      ) : (
        <ul className="space-y-5">
          {items.map((item) => (
            <li key={item.key} className="pop-soft border-t border-line pt-3">
              <h4 className="font-medium">
                {item.title}
                {item.recurring ? <OneDayNote ids={item.ids} evidence={evidence} /> : null}
              </h4>
              {item.meta ? <p className="text-xs text-ink-muted">{item.meta}</p> : null}
              <p className="mt-1 text-sm leading-relaxed text-ink-muted">{item.body}</p>
              <Evidence ids={item.ids} evidence={evidence} />
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h3 className="mb-4 font-display text-2xl font-medium">{title}</h3>
      {children}
    </section>
  );
}

function Grid({ children }: { children: React.ReactNode }) {
  return <div className="grid gap-x-12 gap-y-14 lg:grid-cols-2">{children}</div>;
}
