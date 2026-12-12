import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header border-b-3 border-edge bg-paper">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="group flex items-center gap-3" aria-label="S.E.E.N., Summarising Everything Everyone Neglected, home">
          <span
            aria-hidden
            className="grid size-8 rotate-45 place-items-center border-3 border-edge bg-signal shadow-[3px_3px_0_var(--edge)] transition-transform group-hover:rotate-[135deg]"
          >
            <span className="size-2 bg-white" />
          </span>
          <span className="flex flex-col leading-none">
            <span className="title-card whitespace-nowrap text-xl tracking-[0.12em] sm:text-2xl">
              S.E.E.N.
            </span>
            <span className="mt-1 whitespace-nowrap font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-muted sm:text-[0.68rem]">
              Summarising Everything Everyone Neglected
            </span>
          </span>
        </Link>
        <span className="badge hidden bg-paper-raised text-gold sm:inline-flex">Early build</span>
      </div>
    </header>
  );
}
