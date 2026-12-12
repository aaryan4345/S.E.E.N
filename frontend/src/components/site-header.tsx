import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header sticky top-0 z-30 border-b border-line bg-paper-raised/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="group flex items-center gap-3" aria-label="S.E.E.N., Summarising Everything Everyone Neglected, home">
          {/* Original mark: an eye inside a chat bubble ("seen"), on the story gradient. */}
          <span
            aria-hidden
            className="grid size-9 place-items-center rounded-xl bg-[image:var(--story)] shadow-[var(--shadow-card)] transition-transform group-hover:-rotate-6 group-hover:scale-110"
          >
            <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H10l-4 3v-3H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z" />
              <path d="M7.5 11s1.8-3 4.5-3 4.5 3 4.5 3-1.8 3-4.5 3-4.5-3-4.5-3z" />
              <circle cx="12" cy="11" r="1" fill="#fff" />
            </svg>
          </span>
          <span className="flex flex-col leading-none">
            <span className="title-card whitespace-nowrap text-xl tracking-[0.02em] sm:text-2xl">
              S.E.E.N.
            </span>
            <span className="mt-1 whitespace-nowrap text-[0.62rem] font-medium tracking-[0.02em] text-ink-muted sm:text-[0.7rem]">
              Summarising Everything Everyone Neglected
            </span>
          </span>
        </Link>
        <span className="badge hidden bg-paper-raised text-ok sm:inline-flex">Early build</span>
      </div>
    </header>
  );
}
