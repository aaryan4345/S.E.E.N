import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header border-b border-line">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="group flex items-baseline gap-2" aria-label="Your Chat Universe, home">
          <span aria-hidden className="inline-block size-2.5 translate-y-[-1px] rounded-full bg-signal" />
          <span className="font-display text-xl font-semibold tracking-tight">
            Your Chat Universe
          </span>
        </Link>
        <span className="font-mono text-xs uppercase tracking-[0.14em] text-ink-muted">
          Early build
        </span>
      </div>
    </header>
  );
}
