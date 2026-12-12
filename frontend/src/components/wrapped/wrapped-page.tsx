"use client";

import { useCallback, useEffect, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { ApiError, getWrapped, startWrapped, type WrappedState } from "@/lib/api";
import { ShareSafePrint } from "@/components/ui/share-safe-print";

export function WrappedPage() {
  const { chatId, chat, nameOf } = useChat();
  const [year, setYear] = useState(() => new Date().getFullYear());
  const [person, setPerson] = useState("");
  const [state, setState] = useState<WrappedState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const currentYear = chat ? Number(chat.last_message_at.slice(0, 4)) : year;
  const firstYear = chat ? Number(chat.first_message_at.slice(0, 4)) : year;
  const selectedYear = year > currentYear || year < firstYear ? currentYear : year;
  const refresh = useCallback(async () => {
    try { setState(await getWrapped(chatId, selectedYear, person || undefined)); setError(""); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Wrapped couldn't be loaded."); }
  }, [chatId, selectedYear, person]);
  useEffect(() => { const timer = window.setTimeout(() => void refresh(), 0); return () => window.clearTimeout(timer); }, [refresh]);
  useEffect(() => { if (state && ["queued", "running"].includes(state.status)) { const timer = window.setTimeout(() => void refresh(), 2200); return () => window.clearTimeout(timer); } }, [state, refresh]);
  const create = async (regenerate = false) => { setBusy(true); setError(""); try { setState(await startWrapped(chatId, selectedYear, person || undefined, regenerate)); } catch (e) { setError(e instanceof ApiError ? e.message : "Wrapped couldn't be started."); } finally { setBusy(false); } };
  if (!chat) return <p className="py-16 text-center text-ink-muted">Loading chat…</p>;
  const facts = state?.facts;
  const month = facts?.by_month as { month: string; total: number }[] | undefined;
  const emojis = facts?.top_emoji as { emoji: string; count: number }[] | undefined;
  const phrases = facts?.signature_phrases as Record<string, { phrase: string; messages: number }[]> | undefined;
  const participants = facts?.participants as { id: string; messages: number }[] | undefined;
  const metrics: [string, number][] = facts ? [["Messages", Number(facts.messages)], ["Words", Number(facts.words)], ["Active days", Number(facts.active_days)]] : [];
  const max = Math.max(1, ...(month ?? []).map(item => item.total));
  return <div className="space-y-9">
    <header className="max-w-3xl"><p className="font-mono text-xs uppercase tracking-[.16em] text-ink-muted">The year, measured</p><h2 className="mt-3 font-display text-headline font-medium">Chat Wrapped</h2><p className="mt-3 text-ink-muted">A recap built from the messages in this export. Every count comes from the chat; the short narration adds color.</p></header>
    <section className="flex flex-wrap items-end gap-4 border-y border-line py-5">
      <label className="grid gap-2 text-sm">Year<select className="rounded border border-line bg-paper px-3 py-2" value={selectedYear} onChange={e => setYear(Number(e.target.value))}>{Array.from({ length: Math.max(1, currentYear - firstYear + 1) }, (_, i) => currentYear - i).map(y => <option key={y}>{y}</option>)}</select></label>
      <label className="grid gap-2 text-sm">Recap<select className="min-w-48 rounded border border-line bg-paper px-3 py-2" value={person} onChange={e => setPerson(e.target.value)}><option value="">Whole group</option>{chat.participants.map(p => <option key={p.id} value={p.id}>{p.display_name}</option>)}</select></label>
      <button className="btn-3d btn-cta bg-signal text-white disabled:cursor-not-allowed px-5 py-2.5 text-sm" disabled={busy || ["queued", "running"].includes(state?.status ?? "")} onClick={() => void create(state?.status === "ready")}>{state?.status === "ready" ? "Rewrite narration" : "Create recap"}</button>
    </section>
    {error && <p role="alert" className="text-sm text-danger">{error} <button type="button" className="ml-2 underline" onClick={() => void refresh()}>Retry</button></p>}
    {state?.status === "failed" && <p role="alert" className="text-sm text-danger">{state.job?.error_message ?? "The recap couldn't be created."} <button type="button" className="ml-2 underline" onClick={() => void create()}>Try again</button></p>}
    {state?.status === "ready" && state.job?.status === "failed" && <p role="alert" className="text-sm text-danger">Rewriting the narration failed. {state.job.error_message} The previous recap is still shown.</p>}
    {["queued", "running"].includes(state?.status ?? "") && <p role="status" className="text-ink-muted">{state?.job?.step_label ?? "Preparing the recap…"}</p>}
    {state?.status === "ready" && facts && <article className="max-w-4xl space-y-8">
      <ShareSafePrint />
      <div className="border-l-4 border-signal pl-5"><h3 className="font-display text-3xl">{state.narrative?.headline}</h3><p className="mt-2 text-lg">{state.narrative?.year_summary}</p></div>
      <div className="grid gap-4 sm:grid-cols-3">{metrics.map(([label, value]) => <div key={label} className="pop border border-line bg-paper-raised shadow-[var(--shadow-card)] p-5"><p className="text-sm text-ink-muted">{label}</p><p className="mt-2 font-display text-3xl">{value.toLocaleString()}</p></div>)}</div>
      <section><h3 className="font-display text-xl">The rhythm of {selectedYear}</h3><div className="mt-4 grid grid-cols-6 gap-2 sm:grid-cols-12">{(month ?? []).map(item => <div key={item.month} className="min-w-0"><div className="flex h-28 items-end rounded bg-line"><div className="w-full rounded-t bg-signal" style={{ height: `${Math.max(3, item.total / max * 100)}%` }} title={`${item.total} messages`} /></div><p className="mt-2 text-center text-[10px] text-ink-muted">{item.month.slice(5)}</p><p className="text-center text-[10px]">{item.total}</p></div>)}</div></section>
      {participants && !person && <section><h3 className="font-display text-xl">Who was here</h3><ul className="mt-3 space-y-2">{participants.filter(p => p.messages > 0).sort((a,b) => b.messages-a.messages).map(p => <li key={p.id} className="pop-soft flex justify-between border-b border-line py-2"><span>{nameOf(p.id)}</span><span className="tabular-nums text-ink-muted">{p.messages.toLocaleString()} messages</span></li>)}</ul></section>}
      {emojis?.length ? <section><h3 className="font-display text-xl">Most used emoji</h3><p className="mt-3 text-2xl">{emojis.map(e => <span key={e.emoji} className="mr-4" title={`${e.count} uses`}>{e.emoji}<small className="ml-1 text-xs text-ink-muted">{e.count}</small></span>)}</p></section> : null}
      {phrases && Object.keys(phrases).length > 0 && <section data-private-evidence><h3 className="font-display text-xl">Signature phrases</h3><ul className="mt-3 space-y-2">{Object.entries(phrases).flatMap(([id, items]) => items.map(item => <li key={`${id}-${item.phrase}`} className="border-b border-line py-2">“{item.phrase}” <span className="text-ink-muted">· {nameOf(id)} · {item.messages} messages</span></li>))}</ul></section>}
    </article>}
  </div>;
}
