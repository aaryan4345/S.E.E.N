import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ChatContext } from "@/components/chats/chat-context";
import type { ChatDetail } from "@/lib/api";
import { StatsView } from "./stats-view";

// TEST DOUBLES: the network layer only. The component is real.
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => vi.unstubAllGlobals());

it("shows a computing state for large chats and keeps polling until the server answers", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(jsonResponse({ status: "computing", message_count: 613376 }, 202))
    .mockResolvedValueOnce(
      jsonResponse({ error: { category: "internal_error", message: "Something went wrong.", request_id: "r" } }, 500),
    );
  vi.stubGlobal("fetch", fetchMock);
  render(
    <ChatContext.Provider value={{ chatId: "c1", chat: { id: "c1" } as ChatDetail, nameOf: (id) => id ?? "" }}>
      <StatsView />
    </ChatContext.Provider>,
  );
  expect(await screen.findByText(/Measuring 613,376 messages/)).toBeInTheDocument();
  expect(await screen.findByText("Something went wrong.", {}, { timeout: 4000 })).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
});
