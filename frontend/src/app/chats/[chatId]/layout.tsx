import { Suspense } from "react";
import { ChatShell, ChatShellSkeleton } from "@/components/chats/chat-shell";

export default function ChatLayout({ children, params }: LayoutProps<"/chats/[chatId]">) {
  return (
    <Suspense fallback={<ChatShellSkeleton />}>
      {params.then(({ chatId }) => (
        <ChatShell chatId={chatId}>{children}</ChatShell>
      ))}
    </Suspense>
  );
}
