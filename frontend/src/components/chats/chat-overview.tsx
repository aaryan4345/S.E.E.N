"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { MessageBrowser } from "@/components/chats/message-browser";
import { ParseReport } from "@/components/chats/parse-report";
import { ParticipantsList } from "@/components/chats/participants-list";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { ApiError, deleteChat, getChat, type ChatDetail } from "@/lib/api";
import { formatDateRange, formatDay, pluralise } from "@/lib/format";

type State =
  | { kind: "loading" }
  | { kind: "ready"; chat: ChatDetail }
  | { kind: "missing" }
  | { kind: "error"; message: string };

const PLATFORM_LABELS: Record<string, string> = { android: "Android", ios: "iPhone" };

export function ChatOverview({ chatId }: { chatId: string }) {
  const router = useRouter();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    getChat(chatId).then(
      (chat) => setState({ kind: "ready", chat }),
      (error: unknown) => {
        if (error instanceof ApiError && error.status === 404) setState({ kind: "missing" });
        else
          setState({
            kind: "error",
            message: error instanceof ApiError ? error.message : "This chat couldn't be loaded.",
          });
      },
    );
  }, [chatId, attempt]);

  async function confirmDelete() {
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteChat(chatId);
      router.push("/");
    } catch (error) {
      setDeleteError(error instanceof ApiError ? error.message : "Deletion failed. Please try again.");
      setDeleting(false);
    }
  }

  if (state.kind === "loading") return <ChatOverviewSkeleton />;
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

  const { chat } = state;
  const platform = PLATFORM_LABELS[chat.source_format.split("_")[0]] ?? "WhatsApp";

  return (
    <div className="mx-auto max-w-6xl px-5 pb-20 sm:px-8">
      <header className="pb-10 pt-10 sm:pt-14">
        <Link href="/" className="text-sm text-ink-muted underline-offset-4 hover:text-ink hover:underline">
          ← All chats
        </Link>
        <p className="mt-8 font-mono text-xs uppercase tracking-[0.16em] text-ink-muted">
          {chat.chat_type === "group" ? "Group chat" : "Direct chat"} · {platform} export
        </p>
        <h1 className="mt-3 font-display text-display font-medium break-words">{chat.title}</h1>
        <p className="mt-5 text-lg text-ink-muted">
          {formatDateRange(chat.first_message_at, chat.last_message_at)} ·{" "}
          {pluralise(chat.participant_message_count, "message")} ·{" "}
          {pluralise(chat.participant_count, "person", "people")}
        </p>
      </header>

      <div className="grid gap-12 border-t border-ink pt-8 lg:grid-cols-12 lg:gap-10">
        <div className="lg:col-span-7">
          <ParticipantsList participants={chat.participants} totalMessages={chat.participant_message_count} />
          <p className="mt-6 border-l-2 border-signal pl-4 text-sm text-ink-muted">
            Personality reports, group analysis and your fictional universe are being built next.
            Nothing here is AI-generated yet: everything on this page was read directly from the file.
          </p>
        </div>
        <div className="lg:col-span-5">
          <ParseReport chat={chat} />
        </div>
      </div>

      <div className="mt-14 border-t border-ink pt-8">
        <MessageBrowser chatId={chat.id} participants={chat.participants} />
      </div>

      <section aria-labelledby="privacy-heading" className="mt-14 border-t border-ink pt-8">
        <h2 id="privacy-heading" className="font-display text-2xl font-medium">
          Your data
        </h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-muted">
          This chat is only visible from this browser. It will be deleted automatically on{" "}
          {formatDay(new Date(chat.expires_at))}.
        </p>
        <Button variant="danger" className="mt-4" onClick={() => setConfirming(true)}>
          Delete this chat
        </Button>
      </section>

      <ConfirmDialog
        open={confirming}
        title="Delete this chat?"
        description={`"${chat.title}" and everything read from it will be permanently deleted. This can't be undone.`}
        confirmLabel="Delete chat"
        busy={deleting}
        error={deleteError}
        onConfirm={confirmDelete}
        onCancel={() => {
          setConfirming(false);
          setDeleteError(null);
        }}
      />
    </div>
  );
}

function Notice({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-2xl px-5 py-24 text-center sm:px-8">
      <h1 className="font-display text-headline font-medium">{title}</h1>
      <p className="mt-3 text-ink-muted">{children}</p>
    </div>
  );
}

export function ChatOverviewSkeleton() {
  return (
    <div className="mx-auto max-w-6xl animate-pulse px-5 pt-24 sm:px-8" aria-busy="true" aria-label="Loading chat">
      <div className="h-3 w-40 rounded bg-line" />
      <div className="mt-5 h-14 w-2/3 rounded bg-line" />
      <div className="mt-6 h-4 w-1/2 rounded bg-line" />
    </div>
  );
}
