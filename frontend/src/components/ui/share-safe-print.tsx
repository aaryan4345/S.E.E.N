"use client";

export function ShareSafePrint() {
  return (
    // One small control, not a banner: it appears on several pages, so its explanation sits in
    // the button's description instead of a paragraph repeated on each of them.
    <div className="share-safe-control flex justify-end">
      <button
        type="button"
        onClick={() => window.print()}
        title="Message evidence and signature phrases are left out. In the print dialog, choose Save as PDF to share a copy."
        className="rounded border border-line px-3 py-1.5 text-xs text-ink-muted hover:border-ink hover:text-ink"
      >
        Print or save quote-free view
      </button>
    </div>
  );
}
