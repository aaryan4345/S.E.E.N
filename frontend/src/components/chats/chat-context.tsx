"use client";

import { createContext, useContext } from "react";
import type { ChatDetail } from "@/lib/api";

export type ChatContextValue = {
  chatId: string;
  /** Null while the chat's details are loading; the tab pages render their own loading state. */
  chat: ChatDetail | null;
  /** Display name for a participant ID such as "p3". */
  nameOf: (participantId: string | null | undefined) => string;
};

export const ChatContext = createContext<ChatContextValue | null>(null);

export function useChat(): ChatContextValue {
  const value = useContext(ChatContext);
  if (!value) throw new Error("useChat must be used inside <ChatShell>");
  return value;
}
