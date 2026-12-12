"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { ApiError, deleteAllMyData, listChats, type ChatSummary } from "@/lib/api";
import { formatDateRange, pluralise } from "@/lib/format";

type State = { kind: "loading" } | { kind: "ready"; chats: ChatSummary[] } | { kind: "error" };

/** The visitor's uploaded chats (scoped to this browser's session), plus "delete everything". */
export function RecentChats() {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    listChats().then(
      (result) => setState({ kind: "ready", chats: result.items }),
      () => setState({ kind: "error" }),
    );
  }, [attempt]);

  async function deleteEverything() {
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteAllMyData();
      setConfirming(false);
      setState({ kind: "ready", chats: [] });
    } catch (error) {
      setDeleteError(error instanceof ApiError ? error.message : "Deletion failed. Please try again.");
    } finally {
      setDeleting(false);
    }
  }

  if (state.kind === "loading") return null;
  if (state.kind === "error") {
    return (
      <section className="border-t border-ink py-8">
        <p className="text-sm text-ink-muted">
          Your uploaded chats couldn&apos;t be loaded.{" "}
          <button
            type="button"
            className="text-signal underline-offset-4 hover:underline"
            onClick={() => {
              setState({ kind: "loading" });
              setAttempt((n) => n + 1);
            }}
          >
            Retry
          </button>
        </p>
      </section>
    );
  }
  if (state.chats.length === 0) return null;

  return (
    <section aria-labelledby="your-chats-heading" className="anime-panel anime-panel--sky mb-14 px-5 pb-6 pt-0 sm:px-8">
      <div className="pt-6" />
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-4">
        <h2 id="your-chats-heading" className="font-display text-headline">
          Your chats
        </h2>
        <Button variant="quiet" onClick={() => setConfirming(true)}>
          Delete all my data
        </Button>
      </div>
      <ul>
        {state.chats.map((chat) => (
          <li key={chat.id} className="pop-soft border-t border-line">
            <Link
              href={`/chats/${chat.id}`}
              className="group flex flex-col gap-1 py-4 sm:flex-row sm:items-baseline sm:justify-between"
            >
              <span className="font-display text-xl group-hover:text-signal">
                {chat.title}
              </span>
              <span className="text-sm text-ink-muted">
                {chat.chat_type === "group" ? "Group" : "Direct"} ·{" "}
                {pluralise(chat.participant_count, "person", "people")} ·{" "}
                {pluralise(chat.participant_message_count, "message")} ·{" "}
                {formatDateRange(chat.first_message_at, chat.last_message_at)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <ConfirmDialog
        open={confirming}
        title="Delete all your data?"
        description="This permanently deletes every chat you've uploaded from this browser, along with everything read from them. It can't be undone."
        confirmLabel="Delete everything"
        busy={deleting}
        error={deleteError}
        onConfirm={deleteEverything}
        onCancel={() => {
          setConfirming(false);
          setDeleteError(null);
        }}
      />
    </section>
  );
}
