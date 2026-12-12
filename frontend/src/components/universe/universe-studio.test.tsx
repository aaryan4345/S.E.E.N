import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatContext } from "@/components/chats/chat-context";
import type { ChatDetail } from "@/lib/api";
import { missingPairings, UniverseStudio } from "./universe-studio";

// TEST DOUBLES: the network layer only. The component is real.
function stateFor(url: string) {
  const query = new URL(url, "http://test").searchParams;
  const config = { kind: query.get("kind"), tone: query.get("tone"), custom_name: query.get("custom_name") ?? "" };
  return { status: "not_started", config, ai_available: true, map_ready: true, group_ready: true, job: null, result: null };
}

afterEach(() => vi.unstubAllGlobals());

describe("missingPairings", () => {
  it("names pairing kinds the evidence review left out", () => {
    const kept = ["best_duo", "funniest_duo", "best_team", "unlikely_alliance"].map((kind) => ({ kind }));
    expect(missingPairings(kept)).toEqual(["rival duo"]);
  });

  it("is empty when every kind is present", () => {
    const all = ["best_duo", "funniest_duo", "rival_duo", "best_team", "unlikely_alliance", "chaos_pairing"];
    expect(missingPairings(all.map((kind) => ({ kind })))).toEqual([]);
  });
});

it("ignores a late reply for a selection that is no longer current", async () => {
  const pending: { url: string; resolve: (r: Response) => void }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => new Promise<Response>((resolve) => pending.push({ url: String(url), resolve }))),
  );
  render(
    <ChatContext.Provider value={{ chatId: "c1", chat: { id: "c1", chat_type: "group" } as ChatDetail, nameOf: (id) => id ?? "" }}>
      <UniverseStudio />
    </ChatContext.Provider>,
  );
  const [universe, tone] = screen.getAllByRole("combobox");
  await waitFor(() => expect(pending).toHaveLength(1));
  fireEvent.change(universe, { target: { value: "sitcom" } });
  await waitFor(() => expect(pending).toHaveLength(2));
  fireEvent.change(tone, { target: { value: "comedy" } });
  await waitFor(() => expect(pending).toHaveLength(3));
  const reply = (i: number) =>
    pending[i].resolve(new Response(JSON.stringify(stateFor(pending[i].url)), { headers: { "Content-Type": "application/json" } }));
  reply(2); // current selection answers first
  reply(1); // then the stale sitcom/balanced reply arrives
  reply(0);
  const button = screen.getByRole("button", { name: "Create universe" });
  await waitFor(() => expect(button).toBeEnabled());
  await new Promise((r) => setTimeout(r, 20));
  expect(button).toBeEnabled();
});
