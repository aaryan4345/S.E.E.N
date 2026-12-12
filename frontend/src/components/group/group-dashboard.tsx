"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { ShareSafePrint } from "@/components/ui/share-safe-print";
import { ApiError, getGroup, getPair, startGroup, startPair, type GroupClaim, type GroupState, type PairState } from "@/lib/api";

export function GroupDashboard() {
  const { chatId, chat, nameOf } = useChat();
  const [state, setState] = useState<GroupState | null>(null);
  const [error, setError] = useState("");
  const [pair, setPair] = useState<PairState | null>(null);
  const [pairError, setPairError] = useState("");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(() => getGroup(chatId).then(setState).catch((e: unknown) =>
    setError(e instanceof ApiError ? e.message : "Group analysis couldn't be loaded.")), [chatId]);
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    if (!a || !b || a === b) return;
    let cancelled = false;
    getPair(chatId, a, b).then((value) => { if (!cancelled) setPair(value); }).catch((e: unknown) => { if (!cancelled) setPairError(e instanceof ApiError ? e.message : "Pair analysis couldn't be loaded."); });
    return () => { cancelled = true; };
  }, [chatId, a, b]);
  useEffect(() => {
    if (!state || !["queued", "running"].includes(state.status)) return;
    const timer = window.setTimeout(() => void refresh(), 2500);
    return () => window.clearTimeout(timer);
  }, [state, refresh]);
  useEffect(() => {
    if (!pair || !["queued", "running"].includes(pair.status)) return;
    const timer = window.setTimeout(() => {
      import("@/lib/api").then(({ getPair }) => getPair(chatId, a, b).then(setPair).catch(() => undefined));
    }, 2500);
    return () => window.clearTimeout(timer);
  }, [pair, chatId, a, b]);

  if (!chat) return <p className="py-16 text-center text-ink-muted" aria-busy="true">Loading group analysis…</p>;
  if (!state) return error ? <div className="py-12 text-center"><p role="alert" className="text-danger">{error}</p><button type="button" className="mt-4 rounded border border-ink/25 px-3 py-2 text-sm" onClick={() => void refresh()}>Retry</button></div> : <p className="py-16 text-center text-ink-muted" aria-busy="true">Loading group analysis…</p>;
  const createGroup = async () => {
    setBusy(true); setError("");
    try { setState(await startGroup(chatId)); } catch (e) { setError(e instanceof ApiError ? e.message : "Analysis couldn't start."); }
    finally { setBusy(false); }
  };
  const createPair = async () => {
    setBusy(true); setError("");
    try { setPairError(""); setPair(await startPair(chatId, a, b)); } catch (e) { setPairError(e instanceof ApiError ? e.message : "Pair analysis couldn't start."); }
    finally { setBusy(false); }
  };
  return <div className="space-y-10">
    <header className="max-w-3xl">
      <p className="font-mono text-xs uppercase tracking-[0.16em] text-ink-muted">Observed group patterns</p>
      <h2 className="mt-3 font-display text-headline font-medium">The group, in conversation</h2>
      <p className="mt-3 leading-relaxed text-ink-muted">A portrait of how this chat works: shared humour, conversational contributions, and the ways messages connect. Roles describe chat behaviour only, not anyone’s status outside it.</p>
    </header>
      {chat.chat_type !== "group" && <Notice>This view is for group chats. Pair analysis is still available below.</Notice>}
    {!state.ai_available && <Notice>AI analysis isn’t set up on this server.</Notice>}
    {!state.map_ready && <Notice>Build the <Link className="text-signal underline" href={`/chats/${chatId}/story#map`}>conversation map</Link> first.</Notice>}
    {error && <Notice>{error} <button type="button" className="ml-2 text-signal underline" onClick={() => void refresh()}>Retry</button></Notice>}
    {chat.chat_type === "group" && state.status === "not_started" && <button className="btn-3d btn-cta bg-signal text-white disabled:cursor-not-allowed px-5 py-3 text-sm" disabled={!state.ai_available || !state.map_ready || busy} onClick={createGroup}>Build group portrait</button>}
    {["queued", "running"].includes(state.status) && <p aria-live="polite" className="text-ink-muted">{state.job?.step_label ?? "Starting…"}</p>}
    {state.status === "failed" && <button className="text-signal underline" onClick={createGroup}>Try again</button>}
    {state.result && <>
      <ShareSafePrint />
      <section className="border-y border-line py-7">
        <p className="text-xs uppercase tracking-widest text-ink-muted">Group archetype</p>
        <h3 className="mt-2 font-display text-2xl">{state.result.data.archetype}</h3>
      </section>
      <ClaimSection title="Group portrait" claims={[state.result.data.overview]} evidence={state.result.evidence} nameOf={nameOf} />
      <ClaimSection title="How the conversation moves" claims={state.result.data.dynamics} evidence={state.result.evidence} nameOf={nameOf} />
      <ClaimSection title="Collective humour" claims={state.result.data.collective_humour} evidence={state.result.evidence} nameOf={nameOf} />
      <ClaimSection title="Ways people contribute" claims={state.result.data.roles} evidence={state.result.evidence} nameOf={nameOf} />
      <ClaimSection title="Evidence-backed awards" claims={state.result.data.awards} evidence={state.result.evidence} nameOf={nameOf} />
      <section>
        <h3 className="font-display text-2xl">Reply connections</h3>
        <p className="mt-1 text-sm text-ink-muted">Counts are computed from adjacent participant messages within a conversation.</p>
        <ul className="mt-4 divide-y divide-line border-y border-line">{state.result.reply_stats.slice(0, 12).map((r) => <li className="flex justify-between py-3 text-sm" key={`${r.replier}-${r.replied_to}`}><span>{nameOf(r.replier)} replied after {nameOf(r.replied_to)}</span><span className="font-mono text-ink-muted">{r.count}</span></li>)}</ul>
      </section>
    </>}
    <section className="border-t border-line pt-8">
      <h3 className="font-display text-2xl">Explore a pair</h3>
      <p className="mt-2 text-sm text-ink-muted">Compare observable conversation patterns between two people. No relationship is inferred.</p>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">Person one<select className="rounded border border-line bg-paper px-3 py-2" value={a} onChange={(e) => { setPair(null); setPairError(""); setA(e.target.value); }}><option value="">Choose</option>{chat.participants.map(p => <option key={p.id} value={p.id}>{p.display_name}</option>)}</select></label>
        <label className="grid gap-1 text-sm">Person two<select className="rounded border border-line bg-paper px-3 py-2" value={b} onChange={(e) => { setPair(null); setPairError(""); setB(e.target.value); }}><option value="">Choose</option>{chat.participants.map(p => <option key={p.id} value={p.id}>{p.display_name}</option>)}</select></label>
        <button className="rounded-md border border-ink px-4 py-2 text-sm disabled:opacity-50" disabled={!a || !b || a === b || !state.map_ready || !state.ai_available || busy} onClick={createPair}>Analyse pair</button>
      </div>
      {pairError && <p role="alert" className="mt-4 text-sm text-danger">{pairError} <button type="button" className="underline" onClick={() => { setPairError(""); void getPair(chatId, a, b).then(setPair).catch((e: unknown) => setPairError(e instanceof ApiError ? e.message : "Pair analysis couldn't be loaded.")); }}>Retry</button></p>}
      {pair?.status === "queued" || pair?.status === "running" ? <p className="mt-4 text-sm text-ink-muted" role="status">{pair.job?.step_label ?? "Pair analysis is running…"}</p> : null}
      {pair?.result && <div className="mt-6 space-y-4"><h4 className="font-medium">{nameOf(pair.result.participants[0])} + {nameOf(pair.result.participants[1])}</h4><ClaimSection title="Their conversational dynamic" claims={[pair.result.data.dynamic]} evidence={pair.result.evidence} nameOf={nameOf} /><ClaimSection title="Similarities" claims={pair.result.data.similarities} evidence={pair.result.evidence} nameOf={nameOf} /><ClaimSection title="Differences" claims={pair.result.data.differences} evidence={pair.result.evidence} nameOf={nameOf} /><ClaimSection title="Working together in chat" claims={[pair.result.data.collaboration]} evidence={pair.result.evidence} nameOf={nameOf} /></div>}
    </section>
  </div>;
}

function ClaimSection({ title, claims, evidence, nameOf }: { title: string; claims: GroupClaim[]; evidence: Record<string, { text: string; participant_id: string | null }>; nameOf: (id: string | null) => string }) {
  if (!claims.length) return null;
  return <section><h3 className="font-display text-2xl">{title}</h3><ul className="mt-4 space-y-3">{claims.map((claim, i) => <li key={`${claim.title}-${i}`} className="pop-soft border-l-2 border-signal pl-4"><div className="flex flex-wrap items-center gap-2"><h4 className="font-medium">{claim.title}</h4>{claim.qa_verdict && <span className="rounded border border-line px-2 py-0.5 text-xs text-ink-muted">{claim.qa_verdict === "WEAK_EVIDENCE" ? "Limited evidence" : "Evidence checked"}</span>}</div>{claim.participant_ids.length > 0 && <p className="mt-1 text-xs text-ink-muted">In this chat: {claim.participant_ids.map(nameOf).join(", ")}</p>}<p className="mt-1 text-ink-muted">{claim.text}</p>{claim.qa_verdict === "WEAK_EVIDENCE" && <p className="mt-1 text-xs text-ink-muted">Evidence review: {claim.qa_reason}</p>}<details className="mt-2 text-sm"><summary className="cursor-pointer text-signal">See message evidence ({claim.message_ids.length})</summary><ul className="mt-2 space-y-2">{claim.message_ids.map(id => <li key={id} className="pop-soft rounded bg-paper-raised p-3"><span className="font-mono text-xs">{nameOf(evidence[id]?.participant_id ?? null)}</span><p className="mt-1">{evidence[id]?.text ?? "Evidence unavailable"}</p></li>)}</ul></details></li>)}</ul></section>;
}
function Notice({ children }: { children: React.ReactNode }) { return <p className="rounded-lg border border-line bg-paper-raised p-4 text-sm">{children}</p>; }
