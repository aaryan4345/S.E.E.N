import type { Metadata } from "next";
import { Suspense } from "react";
import { ChatOverview, ChatOverviewSkeleton } from "@/components/chats/chat-overview";

export const metadata: Metadata = { title: "Chat · Your Chat Universe" };

export default function ChatPage({ params }: PageProps<"/chats/[chatId]">) {
  return (
    <Suspense fallback={<ChatOverviewSkeleton />}>
      {params.then(({ chatId }) => (
        <ChatOverview chatId={chatId} />
      ))}
    </Suspense>
  );
}
