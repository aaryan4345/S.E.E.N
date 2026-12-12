"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ChatContext,
  type ChatContextValue,
} from "@/components/chats/chat-context";
import { ApiError, getChat, type ChatDetail } from "@/lib/api";
import { formatDateRange, pluralise } from "@/lib/format";

type State =
  | { kind: "loading" }
  | { kind: "ready"; chat: ChatDetail }
  | { kind: "missing" }
  | { kind: "error"; message: string };

const PLATFORM_LABELS: Record<string, string> = {
  android: "Android",
  ios: "iPhone",
};

const TABS = [
  { href: "", label: "Overview" },
  { href: "/stats", label: "Statistics" },
  { href: "/map", label: "Conversation map" },
  { href: "/people", label: "People" },
  { href: "/group", label: "Group" },
  { href: "/universe", label: "Universe" },
  { href: "/wrapped", label: "Wrapped" },
  { href: "/lore", label: "Lore" },
  { href: "/ask", label: "Ask AI" },
] as const;

export function ChatShell({
  chatId,
  children,
}: {
  chatId: string;
  children: React.ReactNode;
}) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    getChat(chatId).then(
      (chat) => setState({ kind: "ready", chat }),
      (error: unknown) => {
        if (error instanceof ApiError && error.status === 404)
          setState({ kind: "missing" });
        else
          setState({
            kind: "error",
            message:
              error instanceof ApiError
                ? error.message
                : "This chat couldn't be loaded.",
          });
      },
    );
  }, [chatId, attempt]);

  const chat = state.kind === "ready" ? state.chat : null;
  const context = useMemo<ChatContextValue>(() => {
    const names = new Map(
      chat?.participants.map((p) => [p.id, p.display_name]),
    );
    return {
      chatId,
      chat,
      nameOf: (id) => (id ? (names.get(id) ?? id) : "WhatsApp"),
    };
  }, [chatId, chat]);

  if (state.kind === "missing") {
    return (
      <Notice title="This chat isn't here">
        It may have been deleted, expired, or uploaded from a different browser.{" "}
        <Link href="/" className="text-signal underline underline-offset-4">
          Upload a chat
        </Link>
      </Notice>
    );
  }
  if (state.kind === "error") {
    return (
      <Notice title="Something went wrong">
        {state.message}{" "}
        <button
          type="button"
          className="text-signal underline underline-offset-4"
          onClick={() => {
            setState({ kind: "loading" });
            setAttempt((n) => n + 1);
          }}
        >
          Retry
        </button>
      </Notice>
    );
  }

  return (
    <ChatContext.Provider value={context}>
      <div className="mx-auto max-w-6xl px-5 pb-20 sm:px-8">
        {chat ? <ChatHeader chat={chat} /> : <HeaderSkeleton />}
        <ChatTabs chatId={chatId} />
        {/* Always rendered (also while loading) so each tab can show its own loading state. */}
        <div className="anime-panel mt-6">
          <div className="px-5 py-8 sm:px-10 sm:py-10">{children}</div>
        </div>
      </div>
    </ChatContext.Provider>
  );
}

function ChatHeader({ chat }: { chat: ChatDetail }) {
  const platform =
    PLATFORM_LABELS[chat.source_format.split("_")[0]] ?? "WhatsApp";
  return (
    <header className="pt-10 sm:pt-14">
      <Link
        href="/"
        className="inline-block border-2 border-edge bg-paper-raised px-2 py-1 font-mono text-sm text-ink-muted underline-offset-4 hover:text-ink hover:underline"
      >
        ← All chats
      </Link>
      <p className="badge mt-8 bg-paper-raised text-gold">
        {chat.chat_type === "group" ? "Group chat" : "Direct chat"} · {platform}{" "}
        export
      </p>
      <h1 className="title-card mt-3 text-headline break-words sm:text-display">
        {chat.title}
      </h1>
      <p className="mt-5 inline-block border-2 border-edge bg-paper-raised px-3 py-1 text-lg text-ink">
        {formatDateRange(chat.first_message_at, chat.last_message_at)} ·{" "}
        {pluralise(chat.participant_message_count, "message")} ·{" "}
        {pluralise(chat.participant_count, "person", "people")}
      </p>
    </header>
  );
}

function HeaderSkeleton() {
  return (
    <div
      className="animate-pulse pt-10 sm:pt-14"
      aria-busy="true"
      aria-label="Loading chat"
    >
      <div className="h-3 w-20 rounded bg-line" />
      <div className="mt-10 h-3 w-40 rounded bg-line" />
      <div className="mt-5 h-14 w-2/3 rounded bg-line" />
      <div className="mt-6 h-4 w-1/2 rounded bg-line" />
    </div>
  );
}

function ChatTabs({ chatId }: { chatId: string }) {
  const pathname = usePathname();
  const base = `/chats/${chatId}`;
  const listRef = useRef<HTMLUListElement>(null);
  // On narrow screens the tab strip scrolls sideways; keep the current section in view.
  useEffect(() => {
    const list = listRef.current;
    const active = list?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!list || !active || list.scrollWidth <= list.clientWidth) return;
    list.scrollLeft = active.offsetLeft - (list.clientWidth - active.offsetWidth) / 2;
  }, [pathname]);
  return (
    <nav aria-label="Chat sections" className="chat-tabs mt-8">
      {/* The rope the plaques hang from. */}
      <div aria-hidden className="h-2 border-y-2 border-edge bg-[repeating-linear-gradient(-60deg,var(--rope)_0_6px,#a6814a_6px_10px)]" />
      <ul ref={listRef} className="relative flex gap-3 overflow-x-auto px-1 pb-2">
        {TABS.map((tab) => {
          const href = `${base}${tab.href}`;
          // Sub-pages (e.g. one person's profile) keep their section's tab active.
          const active = tab.href === "" ? pathname === href : pathname.startsWith(href);
          return (
            <li key={tab.label}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className="plaque"
              >
                {tab.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function Notice({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="mx-auto max-w-2xl px-5 py-24 text-center sm:px-8">
      <h1 className="font-display text-headline font-medium">{title}</h1>
      <p className="mt-3 text-ink-muted">{children}</p>
    </div>
  );
}

export function ChatShellSkeleton() {
  return (
    <div
      className="mx-auto max-w-6xl animate-pulse px-5 pt-24 sm:px-8"
      aria-busy="true"
      aria-label="Loading chat"
    >
      <div className="h-3 w-40 rounded bg-line" />
      <div className="mt-5 h-14 w-2/3 rounded bg-line" />
      <div className="mt-6 h-4 w-1/2 rounded bg-line" />
    </div>
  );
}
