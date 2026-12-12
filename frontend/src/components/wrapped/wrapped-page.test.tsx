import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ChatContext } from "@/components/chats/chat-context";
import type { ChatDetail } from "@/lib/api";
import { WrappedPage } from "./wrapped-page";

// TEST DOUBLES: the network layer only. The component is real.
afterEach(() => vi.unstubAllGlobals());

it("labels the recap with the chat's year, not today's", async () => {
  const fetchMock = vi.fn(async (url: string) => {
    const year = Number(new URL(url, "http://test").searchParams.get("year"));
    const body = {
      status: "ready", year, participant_id: null, job: null, artifact_id: "a1", created_at: null,
      facts: { messages: 3, words: 9, active_days: 2, by_month: [{ month: "2021-05", total: 3 }], participants: [] },
      narrative: { headline: "A small year", year_summary: "Summary.", highlight: "Highlight." },
    };
    return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  const chat = {
    id: "c1", participants: [], first_message_at: "2021-03-01T10:00:00", last_message_at: "2021-12-01T10:00:00",
  } as unknown as ChatDetail;
  render(
    <ChatContext.Provider value={{ chatId: "c1", chat, nameOf: (id) => id ?? "" }}>
      <WrappedPage />
    </ChatContext.Provider>,
  );
  expect(await screen.findByRole("heading", { name: "The rhythm of 2021" })).toBeInTheDocument();
  expect(String(fetchMock.mock.calls[0][0])).toContain("year=2021");
});
