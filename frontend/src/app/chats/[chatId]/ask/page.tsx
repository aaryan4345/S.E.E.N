import type { Metadata } from "next";
import { AskChat } from "@/components/ask/ask-chat";

export const metadata: Metadata = { title: "Ask AI · Your Chat Universe" };
export default function Page() { return <AskChat />; }
