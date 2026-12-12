import type { Metadata } from "next";
import { ChatOverview } from "@/components/chats/chat-overview";

export const metadata: Metadata = { title: "Chat · S.E.E.N." };

export default function ChatPage() {
  return <ChatOverview />;
}
