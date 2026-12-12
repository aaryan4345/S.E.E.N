"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useChat } from "@/components/chats/chat-context";
import { MessageBrowser } from "@/components/chats/message-browser";
import { ParseReport } from "@/components/chats/parse-report";
import { ParticipantsList } from "@/components/chats/participants-list";
import { StatsView } from "@/components/stats/stats-view";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { ApiError, deleteChat } from "@/lib/api";
import { formatDay } from "@/lib/format";

export function ChatOverview() {
  const { chatId, chat } = useChat();
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  if (!chat) {
    return (
      <div className="animate-pulse space-y-3" aria-busy="true" aria-label="Loading participants">
        <div className="h-4 w-1/3 rounded bg-line" />
        <div className="h-4 w-1/2 rounded bg-line" />
        <div className="h-4 w-2/5 rounded bg-line" />
      </div>
    );
  }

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

  return (
    <>
      <div className="grid gap-12 lg:grid-cols-12 lg:gap-10">
        <div className="lg:col-span-7">
          <ParticipantsList participants={chat.participants} totalMessages={chat.participant_message_count} />
          <p className="mt-6 border-l-2 border-signal pl-4 text-sm leading-relaxed text-ink-muted">
            Everything on this tab was read directly from the file: the{" "}
            <a href="#statistics" className="text-ink underline underline-offset-4">
              measured statistics
            </a>{" "}
            below and every message. In{" "}
            <Link href={`/chats/${chat.id}/story`} className="text-ink underline underline-offset-4">
              Group story
            </Link>{" "}
            the AI maps topics and running jokes, reads the group, and builds your Wrapped and lore.
            Use the sections above for profiles, fictional universes and grounded chat answers.
          </p>
        </div>
        <div className="lg:col-span-5">
          <ParseReport chat={chat} />
        </div>
      </div>

      <section id="statistics" aria-label="Statistics" className="mt-14 scroll-mt-24 border-t border-ink pt-8">
        <StatsView />
      </section>

      <div className="mt-14 border-t border-ink pt-8">
        <MessageBrowser chatId={chat.id} participants={chat.participants} />
      </div>

      <section aria-labelledby="privacy-heading" className="mt-14 border-t border-ink pt-8">
        <h2 id="privacy-heading" className="font-display text-2xl font-medium">
          Your data
        </h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-muted">
          This chat is only visible from this browser. It will be deleted automatically on{" "}
          {formatDay(new Date(chat.expires_at))}, together with everything generated from it.
        </p>
        <Button variant="danger" className="mt-4" onClick={() => setConfirming(true)}>
          Delete this chat
        </Button>
      </section>

      <ConfirmDialog
        open={confirming}
        title="Delete this chat?"
        description={`"${chat.title}" and everything read or generated from it will be permanently deleted. This can't be undone.`}
        confirmLabel="Delete chat"
        busy={deleting}
        error={deleteError}
        onConfirm={confirmDelete}
        onCancel={() => {
          setConfirming(false);
          setDeleteError(null);
        }}
      />
    </>
  );
}
