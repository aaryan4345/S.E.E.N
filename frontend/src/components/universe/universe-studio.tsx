"use client";

import Link from "next/link";
import Image from "next/image";
import { useCallback, useEffect, useRef, useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { AnalysisProgress } from "@/components/map/analysis-progress";
import { ShareSafePrint } from "@/components/ui/share-safe-print";
import {
  ApiError, getUniverse, startUniverse, type UniverseConfig, type UniverseKind,
  type UniverseState, type UniverseTone, getVisual, startVisual, type VisualState,
} from "@/lib/api";

const kinds: { value: UniverseKind; label: string }[] = [
  { value: "anime", label: "Anime" }, { value: "superhero", label: "Superhero" },
  { value: "sitcom", label: "Sitcom" }, { value: "fantasy_kingdom", label: "Fantasy kingdom" },
  { value: "horror_movie", label: "Horror movie" }, { value: "school_drama", label: "School drama" },
  { value: "custom", label: "Custom" },
];
const tones: { value: UniverseTone; label: string }[] = [
  { value: "balanced", label: "Balanced" }, { value: "comedy", label: "Comedy" },
  { value: "drama", label: "Drama" }, { value: "dark_comedy", label: "Dark comedy" },
  { value: "epic", label: "Epic" },
];

export function UniverseStudio() {
  const { chatId, chat, nameOf } = useChat();
  const [config, setConfig] = useState<UniverseConfig>({ kind: "anime", tone: "balanced", custom_name: "" });
  const [state, setState] = useState<UniverseState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const readyToLoad = config.kind !== "custom" || Boolean(config.custom_name.trim());
  // Changing the selection quickly sends overlapping requests; a reply for a selection that is
  // no longer current is dropped so it can't overwrite the newer one.
  const latestConfig = useRef(config);
  useEffect(() => { latestConfig.current = config; }, [config]);
  const refresh = useCallback(async () => {
    if (!readyToLoad) return;
    try {
      const next = await getUniverse(chatId, config);
      if (latestConfig.current !== config) return;
      setState(next); setError("");
    }
    catch (e) {
      if (latestConfig.current !== config) return;
      setError(e instanceof ApiError ? e.message : "The universe could not be loaded.");
    }
  }, [chatId, config, readyToLoad]);

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);
  useEffect(() => {
    if (!state || !["queued", "running"].includes(state.status)) return;
    const timer = window.setTimeout(() => void refresh(), 2500);
    return () => window.clearTimeout(timer);
  }, [state, refresh]);

  const create = async () => {
    setBusy(true); setError("");
    try { setState(await startUniverse(chatId, config)); }
    catch (e) { setError(e instanceof ApiError ? e.message : "The universe could not be started."); }
    finally { setBusy(false); }
  };

  if (!chat) return <p className="py-16 text-center text-ink-muted" aria-busy="true">Loading chat…</p>;
  const stateMatchesConfig = state?.config.kind === config.kind && state.config.tone === config.tone && state.config.custom_name === config.custom_name;
  const currentState = stateMatchesConfig ? state : null;
  const canCreate = chat.chat_type === "group" && currentState?.ai_available && currentState.map_ready && currentState.group_ready && readyToLoad;
  return <div className="space-y-9">
    <header className="max-w-3xl">
      <p className="font-mono text-xs uppercase tracking-[0.16em] text-ink-muted">Fiction</p>
      <h2 className="mt-3 font-display text-headline font-medium">Your group, recast</h2>
      <p className="mt-3 leading-relaxed text-ink-muted">Build one original series with a cast chosen comparatively across the group, then explore the season and the combinations that make it work. Story events are fictional; character explanations show the conversation evidence behind each choice.</p>
    </header>
    {chat.chat_type !== "group" && <Notice>Universe generation is available for group chats.</Notice>}
    <section className="flex flex-wrap items-end gap-4 border-y border-line py-6">
      <label className="grid gap-2 text-sm">Universe
        <select className="min-w-52 rounded border border-line bg-paper px-3 py-2" value={config.kind} onChange={e => setConfig(c => ({ ...c, kind: e.target.value as UniverseKind, custom_name: "" }))}>
          {kinds.map(k => <option key={k.value} value={k.value}>{k.label}</option>)}
        </select>
      </label>
      {config.kind === "custom" && <label className="grid gap-2 text-sm">Custom universe
        <input className="min-w-56 rounded border border-line bg-paper px-3 py-2" maxLength={60} value={config.custom_name} onChange={e => setConfig(c => ({ ...c, custom_name: e.target.value }))} placeholder="For example, a space station" />
      </label>}
      <label className="grid gap-2 text-sm">Tone
        <select className="min-w-40 rounded border border-line bg-paper px-3 py-2" value={config.tone} onChange={e => setConfig(c => ({ ...c, tone: e.target.value as UniverseTone }))}>
          {tones.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
        </select>
      </label>
      <button type="button" className="btn-3d btn-cta bg-signal text-white disabled:cursor-not-allowed px-5 py-2.5 text-sm" disabled={!canCreate || busy} onClick={create}>{currentState?.status === "ready" ? "Create this version" : "Create universe"}</button>
    </section>
    {currentState && !currentState.map_ready && <Notice>Build the <Link className="text-signal underline" href={`/chats/${chatId}/story#map`}>conversation map</Link> first.</Notice>}
    {currentState && currentState.map_ready && !currentState.group_ready && <Notice>Build the <Link className="text-signal underline" href={`/chats/${chatId}/story#group`}>group portrait</Link> first.</Notice>}
    {currentState && !currentState.ai_available && <Notice>AI analysis isn’t set up on this server.</Notice>}
    {error && <Notice>{error} <button className="ml-2 text-signal underline" onClick={() => void refresh()}>Retry</button></Notice>}
    {currentState?.job && ["queued", "running"].includes(currentState.status) && <AnalysisProgress job={currentState.job} title="Building your fictional universe" note="The cast, season, and compatibility are generated together so the story stays coherent." />}
    {currentState?.status === "failed" && <Notice>{currentState.job?.error_message ?? "Universe generation failed."} <button className="ml-2 text-signal underline" onClick={create}>Try again</button></Notice>}
    {currentState?.result && <UniverseResultView chatId={chatId} state={currentState} nameOf={nameOf} />}
    {!state && config.kind === "custom" && !config.custom_name.trim() && <p className="text-sm text-ink-muted">Enter a name for your custom setting to check whether a saved version exists.</p>}
  </div>;
}

function UniverseResultView({ chatId, state, nameOf }: { chatId: string; state: UniverseState; nameOf: (id: string | null) => string }) {
  const result = state.result;
  if (!result) return null;
  const { data, evidence } = result;
  return <article className="space-y-12">
    <ShareSafePrint />
    <header className="border-b border-line pb-8">
      <p className="font-mono text-xs uppercase tracking-[0.16em] text-signal">Fictional series · {data.genre}</p>
      <h2 className="mt-3 font-display text-4xl font-medium sm:text-5xl">{data.series_title}</h2>
      <p className="mt-3 text-xl text-ink-muted">{data.tagline}</p>
      <p className="mt-6 max-w-3xl leading-relaxed">{data.group_identity}</p>
    </header>
    <p className="text-xs text-ink-muted">Artwork is generated only when you ask for it. Gemini image access may require billing and may be unavailable on the free tier.</p>
    <VisualPanel chatId={chatId} config={state.config} subject="poster" title="Create the cast poster" />
    <section>
      <SectionTitle>Meet the cast</SectionTitle>
      <div className="mt-5 grid gap-4 md:grid-cols-2">
        {data.cast.map(person => <article key={person.participant_id} className="pop border border-line bg-paper-raised shadow-[var(--shadow-card)] p-5">
          <VisualPanel chatId={chatId} config={state.config} subject={person.participant_id} title="Character portrait" />
          <p className="font-mono text-xs uppercase tracking-widest text-signal">{person.role} · {person.archetype}</p>
          <h3 className="mt-2 font-display text-2xl">{nameOf(person.participant_id)}</h3>
          <p className="mt-3 text-sm text-ink-muted">{person.explanation}</p>
          <p className="mt-3 text-sm leading-relaxed"><span className="font-mono text-xs uppercase tracking-wide text-ink-muted">Backstory · fiction </span>{person.backstory}</p>
          <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
            <Entry label="Power" value={person.superpower} /><Entry label="Story weakness" value={person.fictional_weakness} />
            <Entry label="Character arc" value={person.character_arc} /><Entry label="Signature move" value={person.signature_move} />
            <Entry label="Catchphrase" value={person.catchphrase} />
          </dl>
          <Evidence ids={person.message_ids} evidence={evidence} nameOf={nameOf} verdict={person.qa_verdict} />
        </article>)}
      </div>
    </section>
    <section className="max-w-3xl space-y-8">
      <div><SectionTitle>The world</SectionTitle><Story text={data.setting} /></div>
      <div><SectionTitle>The central conflict</SectionTitle><Story text={data.main_conflict} /></div>
      <div><SectionTitle>The season arc</SectionTitle><Story text={data.season_arc} /></div>
    </section>
    <section>
      <SectionTitle>Episodes</SectionTitle>
      <ol className="mt-5 space-y-6">
        {data.episodes.map((episode, i) => <li key={`${episode.title}-${i}`} className="pop border border-line bg-paper-raised shadow-[var(--shadow-card)] p-5 sm:p-7">
          <p className="font-mono text-xs uppercase tracking-widest text-signal">Episode {String(i + 1).padStart(2, "0")} · Spotlight: {episode.spotlight.map(nameOf).join(", ")}</p>
          <h4 className="mt-2 font-display text-2xl">{episode.title}</h4>
          <p className="mt-2 text-lg italic text-ink-muted">{episode.logline}</p>
          <div className="mt-4 max-w-3xl space-y-3 leading-relaxed">{episode.story.map((paragraph, j) => <p key={j}>{paragraph}</p>)}</div>
          <div className="callout mt-5 max-w-3xl p-4"><p className="font-mono text-xs uppercase tracking-widest text-gold">Key scene</p><p className="mt-1 leading-relaxed">{episode.key_scene}</p></div>
          <p className="mt-4 font-medium">Next time: <span className="font-normal italic">{episode.cliffhanger}</span></p>
        </li>)}
      </ol>
    </section>
    <section className="grid gap-8 border-t border-line pt-8 md:grid-cols-[2fr_1fr]"><div><SectionTitle>Finale</SectionTitle><Story text={data.finale} /></div><div><SectionTitle>Post-credit scene</SectionTitle><Story text={data.post_credit_scene} /></div></section>
    <section><SectionTitle>Compatibility, in this universe</SectionTitle><p className="mt-2 text-sm text-ink-muted">These are fictional team dynamics based on chat patterns, not real-world relationships.</p>{missingPairings(data.compatibility).length > 0 && <p className="mt-2 text-sm text-ink-muted">Left out because the chat doesn’t show it: {missingPairings(data.compatibility).join(", ")}.</p>}<div className="mt-4 grid gap-3 sm:grid-cols-2">{data.compatibility.map((pair, i) => <article className="pop-soft border-l-2 border-signal pl-4" key={`${pair.kind}-${i}`}><p className="font-mono text-xs uppercase tracking-widest text-ink-muted">{pair.kind.replaceAll("_", " ")}</p><h3 className="mt-1 font-medium">{pair.title}</h3><p className="mt-2 text-sm text-ink-muted">{pair.explanation}</p><p className="mt-2 text-xs">{pair.participant_ids.map(nameOf).join(" · ")}</p><Evidence ids={pair.message_ids} evidence={evidence} nameOf={nameOf} verdict={pair.qa_verdict} /></article>)}</div></section>
  </article>;
}

function Evidence({ ids, evidence, nameOf, verdict }: { ids: string[]; evidence: Record<string, { text: string; participant_id: string | null }>; nameOf: (id: string | null) => string; verdict: string | null }) {
  return <details className="mt-4 text-sm"><summary className="cursor-pointer text-signal">Evidence checked · {ids.length} message{ids.length === 1 ? "" : "s"}{verdict === "WEAK_EVIDENCE" ? " · limited support" : ""}</summary><ul className="mt-2 space-y-2">{ids.map(id => <li key={id} className="pop-soft rounded bg-paper-raised p-3"><span className="font-mono text-xs text-ink-muted">{nameOf(evidence[id]?.participant_id ?? null)}</span><p className="mt-1">{evidence[id]?.text ?? "Evidence unavailable"}</p></li>)}</ul></details>;
}
function VisualPanel({ chatId, config, subject, title }: { chatId: string; config: UniverseConfig; subject: string; title: string }) {
  const [state, setState] = useState<VisualState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(async () => {
    try { setState(await getVisual(chatId, config, subject)); setError(""); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Artwork status could not be loaded."); }
  }, [chatId, config, subject]);
  useEffect(() => { const timer = window.setTimeout(() => void refresh(), 0); return () => window.clearTimeout(timer); }, [refresh]);
  useEffect(() => {
    if (!state || !["queued", "running"].includes(state.status)) return;
    const timer = window.setTimeout(() => void refresh(), 2200);
    return () => window.clearTimeout(timer);
  }, [state, refresh]);
  const create = async () => {
    setBusy(true); setError("");
    try { setState(await startVisual(chatId, config, subject)); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Artwork could not be started."); }
    finally { setBusy(false); }
  };
  const matches = state?.subject === subject && state.config.kind === config.kind && state.config.tone === config.tone && state.config.custom_name === config.custom_name;
  const current = matches ? state : null;
  return <section className="border-y border-line py-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h3 className="font-medium">{title}</h3>
      {current?.asset ? <p className="text-xs text-ink-muted">Original artwork · {current.asset.mime_type}</p> : <button type="button" className="rounded border border-line px-3 py-2 text-sm disabled:opacity-50" onClick={() => void create()} disabled={busy || !current?.ai_available || ["queued", "running"].includes(current?.status ?? "")}>{current?.status === "unavailable" ? "Retry image generation" : "Generate artwork"}</button>}
    </div>
    {current?.job && ["queued", "running"].includes(current.status) && <p className="mt-3 text-sm text-ink-muted" aria-live="polite">{current.status === "queued" ? "Waiting for image generation…" : current.job.step_label}</p>}
    {current?.status === "unavailable" && <p role="status" className="mt-3 text-sm text-ink-muted">Image generation is unavailable for this Gemini tier or model. Your text universe is still ready.</p>}
    {current?.status === "failed" && <p role="alert" className="mt-3 text-sm text-ink-muted">{current.job?.error_message ?? "The artwork could not be generated."} <button className="text-signal underline" onClick={() => void create()}>Try again</button></p>}
    {error && <p role="alert" className="mt-3 text-sm text-ink-muted">{error} <button className="text-signal underline" onClick={() => void refresh()}>Retry</button></p>}
    {current?.asset && <Image src={current.asset.url} alt={title} width={960} height={960} unoptimized className="mt-4 h-auto max-h-[36rem] w-full rounded-sm object-contain" />}
    {current?.visual_spec && <details className="mt-3 text-xs text-ink-muted"><summary className="cursor-pointer">Visual direction</summary><p className="mt-2">{current.visual_spec.style_direction} {current.visual_spec.composition}</p></details>}
  </section>;
}
/** Long story text; the model may separate paragraphs with blank lines. */
function Story({ text }: { text: string }) {
  return <div className="mt-3 space-y-3 leading-relaxed">{text.split(/\n\s*\n/).map((paragraph, i) => <p key={i}>{paragraph}</p>)}</div>;
}
function Entry({ label, value }: { label: string; value: string }) { return <div><dt className="text-xs uppercase tracking-wide text-ink-muted">{label}</dt><dd className="mt-1">{value}</dd></div>; }
function SectionTitle({ children }: { children: React.ReactNode }) { return <h3 className="font-display text-2xl font-medium">{children}</h3>; }
function Notice({ children }: { children: React.ReactNode }) { return <p className="rounded-lg border border-line bg-paper-raised p-4 text-sm">{children}</p>; }

const PAIRING_KINDS = ["best_duo", "funniest_duo", "rival_duo", "best_team", "unlikely_alliance"];

/** Pairing kinds the evidence review removed, named so an omission is never silent. */
export function missingPairings(items: { kind: string }[]): string[] {
  const present = new Set(items.map((item) => item.kind));
  return PAIRING_KINDS.filter((kind) => !present.has(kind)).map((kind) => kind.replaceAll("_", " "));
}
