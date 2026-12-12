"use client";

export function ShareSafePrint() {
  return (
    <div className="share-safe-control flex flex-wrap items-center gap-x-3 gap-y-1 border-y border-line py-3">
      <button
        type="button"
        onClick={() => window.print()}
        className="rounded border border-ink/25 px-3 py-2 text-sm hover:border-ink"
      >
        Print or save quote-free view
      </button>
      <p className="text-xs text-ink-muted">
        Message evidence and signature phrases are left out. In the print dialog, choose Save as PDF to share a copy.
      </p>
    </div>
  );
}
