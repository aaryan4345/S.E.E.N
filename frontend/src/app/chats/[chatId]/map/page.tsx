import type { Metadata } from "next";
import { ConversationMap } from "@/components/map/conversation-map";

export const metadata: Metadata = { title: "Conversation map · Your Chat Universe" };

export default function MapPage() {
  return <ConversationMap />;
}
