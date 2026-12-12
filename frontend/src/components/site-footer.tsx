import { SystemStatus } from "@/components/system-status";

export function SiteFooter() {
  return (
    <footer className="site-footer border-t border-line bg-paper-raised">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-8 sm:flex-row sm:items-start sm:justify-between sm:px-8">
        <p className="max-w-md text-sm leading-relaxed text-ink-muted">
          Results describe patterns in a conversation, not who someone really is. Fictional content
          is clearly labelled as fiction.
        </p>
        <SystemStatus />
      </div>
    </footer>
  );
}
