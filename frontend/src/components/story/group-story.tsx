"use client";

import { useEffect, useState } from "react";
import { GroupDashboard } from "@/components/group/group-dashboard";
import { ConversationMap } from "@/components/map/conversation-map";
import { LorePage } from "@/components/wrapped/lore-page";
import { WrappedPage } from "@/components/wrapped/wrapped-page";

/**
 * One tab for everything about the group as a whole: the conversation map (which the others
 * build on), the group reading, Chat Wrapped and the lore archive. Only the chosen section is
 * mounted, so each loads (and polls its jobs) only while it is open. The choice lives in the URL
 * hash (#map, #group, #wrapped, #lore) so it survives reloads and old links can point at it.
 */
const SECTIONS = [
  { id: "map", label: "Conversation map", hint: "Topics, jokes, moments" },
  { id: "group", label: "The group", hint: "Roles, humour, awards" },
  { id: "wrapped", label: "Wrapped", hint: "The year in numbers" },
  { id: "lore", label: "Lore", hint: "Inside jokes, eras" },
] as const;
type SectionId = (typeof SECTIONS)[number]["id"];

function fromHash(): SectionId {
  const hash = typeof window === "undefined" ? "" : window.location.hash.slice(1);
  return SECTIONS.find((s) => s.id === hash)?.id ?? "map";
}

export function GroupStory() {
  const [section, setSection] = useState<SectionId>("map");

  useEffect(() => {
    const sync = () => setSection(fromHash());
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  function choose(id: SectionId) {
    setSection(id);
    window.history.replaceState(null, "", `#${id}`);
  }

  return (
    <div>
      <div
        role="tablist"
        aria-label="Group story sections"
        className="mb-10 grid grid-cols-2 gap-3 lg:grid-cols-4"
      >
        {SECTIONS.map((s) => {
          const active = s.id === section;
          return (
            <button
              key={s.id}
              type="button"
              role="tab"
              id={`story-tab-${s.id}`}
              aria-selected={active}
              aria-controls="story-panel"
              onClick={() => choose(s.id)}
              className={`pop min-w-0 border px-3 py-3 text-left sm:px-4 ${
                active ? "border-signal bg-signal text-signal-ink shadow-[var(--shadow-card)]" : "border-line bg-paper-raised text-ink"
              }`}
            >
              <span className="block font-display text-sm leading-tight break-words min-[400px]:text-base sm:text-lg">{s.label}</span>
              <span className={`block font-mono text-xs ${active ? "text-signal-ink" : "text-ink-muted"}`}>
                {s.hint}
              </span>
            </button>
          );
        })}
      </div>
      <div
        role="tabpanel"
        id="story-panel"
        aria-labelledby={`story-tab-${section}`}
        // A link inside a section that points at another section of this tab (e.g. "build the
        // conversation map first") changes only the hash, which Next.js does without a
        // hashchange event; switch sections here instead.
        onClickCapture={(event) => {
          const link = (event.target as HTMLElement).closest("a");
          if (!link) return;
          const url = new URL(link.href, window.location.href);
          const target = SECTIONS.find((s) => `#${s.id}` === url.hash);
          if (url.pathname === window.location.pathname && target) {
            event.preventDefault();
            choose(target.id);
            window.scrollTo({ top: 0 });
          }
        }}
      >
        {section === "map" ? <ConversationMap /> : null}
        {section === "group" ? <GroupDashboard /> : null}
        {section === "wrapped" ? <WrappedPage /> : null}
        {section === "lore" ? <LorePage /> : null}
      </div>
    </div>
  );
}
