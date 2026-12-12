import type { Metadata } from "next";
import { ChatOverview } from "@/components/chats/chat-overview";

export const metadata: Metadata = { title: "Chat · Your Chat Universe" };

export default function ChatPage() {
  return <ChatOverview />;
}
