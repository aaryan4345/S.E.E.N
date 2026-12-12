"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { useChat } from "@/components/chats/chat-context";
import {
  ApiError, askChat, getAskStatus, type AskResult, type AskStatus,
} from "@/lib/api";

type Turn = { id: number; question: string; result?: AskResult; error?: string };

export function AskChat() {
  const { chatId, chat, nameOf } = useChat();
  const [status, setStatus] = useState<AskStatus | null>(null);
  const [statusError, setStatusError] = useState("");
  const [question, setQuestion] = useState("");
  const [participant, setParticipant] = useState("");
  const [consentChecked, setConsentChecked] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [sending, setSending] = useState(false);
  const consentId = useId();

  useEffect(() => {
    let active = true;
    getAskStatus(chatId).then(
      value => { if (active) { setStatus(value); setStatusError(""); } },
      (error: unknown) => { if (active) setStatusError(error instanceof ApiError ? error.message : "Ask AI isn't available right now."); },
    );
    return () => { active = false; };
  }, [chatId]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const asked = question.trim();
    if (!asked || sending) return;
    const needsConsent = status?.ai_consent_at == null;
    if (needsConsent && !consentChecked) return;
    const turnId = Date.now();
    setTurns(items => [...items, { id: turnId, question: asked }]);
    setQuestion("");
    setSending(true);
    try {
      const result = await askChat(chatId, {
        question: asked,
        participant_id: participant || undefined,
        consent: needsConsent,
      });
      setTurns(items => items.map(item => item.id === turnId ? { ...item, result } : item));
      if (needsConsent) setStatus(value => value ? { ...value, ai_consent_at: new Date().toISOString() } : value);
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "The question couldn't be answered. Try again.";
      setTurns(items => items.map(item => item.id === turnId ? { ...item, error: message } : item));
    } finally {
      setSending(false);
    }
  };

  if (!chat || !status) return <p className="py-16 text-center text-ink-muted" aria-busy="true">Loading Ask AI…</p>;
  if (statusError) return <p role="alert" className="py-12 text-center text-danger">{statusError}</p>;
  return <div className="mx-auto max-w-3xl space-y-8">
    <header><p className="font-mono text-xs uppercase tracking-[.16em] text-ink-muted">Grounded chat search</p><h2 className="mt-3 font-display text-headline font-medium">Ask AI</h2><p className="mt-3 text-ink-muted">Answers use a small set of matching messages and nearby context, not the full conversation. Open the evidence under an answer to check it yourself.</p></header>
    {!status.ai_available && <p className="callout p-4 text-sm">AI analysis isn’t set up on this server.</p>}
    <section aria-label="Answers" className="space-y-5">
      {!turns.length && <p className="border-y border-line py-6 text-sm text-ink-muted">Try asking what the group planned, when a mentioned event happened, or who offered to do something.</p>}
      {turns.map(turn => <article key={turn.id} className="space-y-3">
        <p className="bubble bubble--out max-w-[90%] text-ink">{turn.question}</p>
        {turn.error ? <p role="alert" className="bubble bubble--in mr-auto max-w-[90%] text-sm">{turn.error}</p> : turn.result ? <div className="bubble bubble--in mr-auto max-w-[90%]"><p className="leading-relaxed">{turn.result.answer}</p>
          {turn.result.citations.length > 0 && <details className="mt-3 border-t border-line pt-3"><summary className="cursor-pointer text-sm text-signal">Check message evidence ({turn.result.citations.length})</summary><ul className="mt-3 space-y-3">{turn.result.citations.map(id => { const message = turn.result?.evidence[id]; return message ? <li key={id} className="bubble bubble--quote"><p className="text-xs text-ink-muted">{nameOf(message.participant_id)} · {new Date(message.sent_at).toLocaleString()}</p><p className="mt-1 whitespace-pre-wrap text-sm">{message.text || `[${message.kind}]`}</p></li> : null; })}</ul></details>}
          {turn.result.not_found && <p className="mt-2 text-xs text-ink-muted">No answer was generated from unrelated or insufficient messages.</p>}
        </div> : <p role="status" className="bubble bubble--in mr-auto max-w-[90%] text-sm text-ink-muted">Searching relevant messages and checking the answer…</p>}
      </article>)}
    </section>
    <form onSubmit={submit} className="space-y-4 border-t border-line pt-5">
      {status.ai_consent_at === null && <label htmlFor={consentId} className="flex items-start gap-3 rounded-2xl border border-line p-3 text-sm"><input id={consentId} type="checkbox" checked={consentChecked} onChange={event => setConsentChecked(event.target.checked)} className="mt-1 accent-signal"/><span>I have permission to send this chat to Google Gemini. Only matching messages and nearby context are sent for each question. On the free tier, Google may use content to improve its products.</span></label>}
      <div className="flex flex-wrap items-end gap-2 rounded-[1.75rem] border border-line bg-paper-raised p-2 shadow-[var(--shadow-card)]">
        <label className="sr-only" htmlFor="ask-participant">Limit search to a participant</label>
        <select id="ask-participant" aria-label="Limit search to a participant" className="text-sm max-sm:basis-full" value={participant} onChange={event => setParticipant(event.target.value)}><option value="">Whole chat</option>{chat.participants.map(item => <option key={item.id} value={item.id}>{item.display_name}</option>)}</select>
        <label className="sr-only" htmlFor="ask-question">Your question</label>
        <textarea id="ask-question" value={question} onChange={event => setQuestion(event.target.value)} onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} maxLength={500} rows={1} placeholder="Message · ask about something in this chat…" className="min-h-11 min-w-0 flex-1 resize-none text-sm" />
        <button type="submit" disabled={!status.ai_available || sending || !question.trim() || (status.ai_consent_at === null && !consentChecked)} aria-label={sending ? "Searching…" : "Ask"} title="Ask" className="btn-3d btn-cta grid size-11 shrink-0 place-items-center text-white disabled:cursor-not-allowed"><svg aria-hidden viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h13M13 6l6 6-6 6" /></svg></button>
      </div>
    </form>
  </div>;
}
