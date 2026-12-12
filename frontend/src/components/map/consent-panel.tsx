"use client";

import { useEffect, useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { getConfig } from "@/lib/api";

export function ConsentPanel({
  needsConsent,
  retry,
  busy,
  error,
  onStart,
}: {
  needsConsent: boolean;
  retry: boolean;
  busy: boolean;
  error: string | null;
  onStart: (consent: boolean) => void;
}) {
  const [agreed, setAgreed] = useState(false);
  const [tier, setTier] = useState<"free" | "paid" | null>(null);
  const checkboxId = useId();

  useEffect(() => {
    getConfig().then(
      (config) => setTier(config.ai_tier),
      () => setTier(null),
    );
  }, []);

  return (
    <div className="mt-6 border-t border-ink pt-6">
      {needsConsent ? (
        <>
          <h3 className="font-display text-xl font-medium">Before the AI reads this chat</h3>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-ink-muted">
            <li>The chat’s messages and participant names are sent to Google Gemini to be analysed.</li>
            {tier === "free" ? (
              <li>
                This server uses Gemini’s free tier: Google may use the content it receives to improve its
                products.
              </li>
            ) : tier === "paid" ? (
              <li>
                This server uses a paid Gemini plan; Google’s terms for paid use say it doesn’t use the content
                to improve its products.
              </li>
            ) : (
              <li>Google’s terms for the Gemini API apply to the content it receives.</li>
            )}
            <li>Results are saved with this chat and deleted with it.</li>
          </ul>
          <div className="mt-4 flex items-start gap-3">
            <input
              id={checkboxId}
              type="checkbox"
              className="mt-1 size-4 accent-[var(--signal)]"
              checked={agreed}
              onChange={(e) => setAgreed(e.target.checked)}
            />
            <label htmlFor={checkboxId} className="text-sm leading-relaxed">
              I have permission from the people in this chat to send it to Google Gemini for analysis.
            </label>
          </div>
        </>
      ) : null}
      <Button
        className="mt-5"
        disabled={busy || (needsConsent && !agreed)}
        onClick={() => onStart(needsConsent ? agreed : false)}
      >
        {busy ? "Starting…" : retry ? "Try again" : "Build the conversation map"}
      </Button>
      {retry && !needsConsent ? (
        <p className="mt-2 text-xs text-ink-muted">Parts that already finished are reused, not sent again.</p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-3 text-sm text-error">
          {error}
        </p>
      ) : null}
    </div>
  );
}
