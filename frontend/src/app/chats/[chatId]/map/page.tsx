import type { Metadata } from "next";
import { ConversationMap } from "@/components/map/conversation-map";

export const metadata: Metadata = { title: "Conversation map · S.E.E.N." };

export default function MapPage() {
  return <ConversationMap />;
}
