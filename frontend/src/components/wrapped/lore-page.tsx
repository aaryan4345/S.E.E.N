"use client";

import { useEffect, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { ShareSafePrint } from "@/components/ui/share-safe-print";
import { ApiError, getLore, type LoreState } from "@/lib/api";

export function LorePage() {
  const { chatId } = useChat();
  const [state, setState] = useState<LoreState | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let cancelled = false;
    getLore(chatId).then(
      value => { if (!cancelled) setState(value); },
      (e: unknown) => { if (!cancelled) setError(e instanceof ApiError ? e.message : "The lore archive couldn't be loaded."); },
    );
    return () => { cancelled = true; };
  }, [chatId, attempt]);
  if (error) return <div className="py-12 text-center"><p role="alert" className="text-danger">{error}</p><button type="button" className="mt-4 rounded border border-ink/25 px-3 py-2 text-sm" onClick={() => { setError(""); setAttempt(value => value + 1); }}>Retry</button></div>;
  if (!state) return <p className="py-16 text-center text-ink-muted" aria-busy="true">Loading the lore archive…</p>;
  if (state.status === "map_required") return <section className="mx-auto max-w-2xl py-14 text-center"><p className="font-mono text-xs uppercase tracking-[.16em] text-ink-muted">Group history</p><h2 className="mt-3 font-display text-headline">Start with the conversation map</h2><p className="mt-3 text-ink-muted">The archive is built from reviewed themes and references in the map, with message evidence attached.</p><a className="mt-5 inline-block text-signal underline" href={`/chats/${chatId}/map`}>Open conversation map</a></section>;
  const sections = [
    ["Topics", state.topics.map(item => ({ title: item.label, description: item.description, ids: item.message_ids }))],
    ["Running jokes", state.running_jokes.map(item => ({ title: item.title, description: item.description, ids: item.message_ids, origin: item.origin_message_id }))],
    ["Traditions", state.traditions.map(item => ({ title: item.title, description: item.description, ids: item.message_ids }))],
    ["Group habits", state.interaction_patterns.map(item => ({ title: "Observed pattern", description: item.description, ids: item.message_ids }))],
    ["Recurring references", state.references.map(item => ({ title: item.name, description: item.description, ids: item.message_ids }))],
    ["Nicknames", state.nicknames.map(item => ({ title: item.nickname, description: item.description, ids: item.message_ids }))],
    ["Incidents", state.incidents.map(item => ({ title: item.title, description: item.description, ids: item.message_ids }))],
    ["Eras and periods", state.periods.map(item => ({ title: item.label, description: item.description, ids: [item.start_message_id, item.end_message_id] }))],
  ] as const;
  return <div className="space-y-9"><header className="max-w-3xl"><p className="font-mono text-xs uppercase tracking-[.16em] text-ink-muted">The group&apos;s history</p><h2 className="mt-3 font-display text-headline font-medium">Lore archive</h2><p className="mt-3 text-ink-muted">Themes and inside references grounded in the conversation map. Each entry links to the exact messages used as evidence.</p></header><ShareSafePrint /><p className="max-w-3xl leading-relaxed">{state.overview}</p>
    {sections.map(([title, items]) => items.length ? <section key={title}><h3 className="font-display text-2xl">{title}</h3><div className="mt-4 grid gap-4 md:grid-cols-2">{items.map((item, index) => <article key={`${item.title}-${index}`} className="border border-line p-5"><h4 className="font-medium">{item.title}</h4><p className="mt-2 text-sm leading-relaxed text-ink-muted">{item.description}</p><details className="mt-4"><summary className="cursor-pointer text-sm text-signal">View evidence ({item.ids.length})</summary><ul className="mt-3 space-y-3">{item.ids.map(id => state.evidence[id] ? <li key={id} className="border-l-2 border-line pl-3"><p className="text-xs text-ink-muted">{new Date(state.evidence[id].sent_at).toLocaleString()}</p><p className="mt-1 whitespace-pre-wrap text-sm">{state.evidence[id].text || `[${state.evidence[id].kind}]`}</p></li> : null)}</ul></details></article>)}</div></section> : null)}
  </div>;
}
