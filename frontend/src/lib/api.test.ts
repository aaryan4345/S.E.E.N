import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { deleteChat, forgetCached, getChat, getStats } from "./api";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("session cache for fixed chat data", () => {
  beforeEach(() => forgetCached());
  afterEach(() => vi.unstubAllGlobals());

  it("asks the server once for a chat, however many components want it", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json({ id: "c1" })));
    vi.stubGlobal("fetch", fetchMock);
    const [a, b] = await Promise.all([getChat("c1"), getChat("c1")]);
    await getChat("c1");
    expect(a).toEqual(b);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("does not keep a 'still computing' statistics answer", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ status: "computing", message_count: 9 }, 202))
      .mockResolvedValueOnce(json({ totals: {} }));
    vi.stubGlobal("fetch", fetchMock);
    await getStats("c1");
    await getStats("c1");
    await getStats("c1");
    expect(fetchMock).toHaveBeenCalledTimes(2); // pending, then ready (and then cached)
  });

  it("does not keep failures", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ error: { message: "down" } }, 503))
      .mockResolvedValueOnce(json({ id: "c1" }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(getChat("c1")).rejects.toBeTruthy();
    await expect(getChat("c1")).resolves.toEqual({ id: "c1" });
  });

  it("forgets a chat when it is deleted", async () => {
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) =>
      Promise.resolve(init?.method === "DELETE" ? new Response(null, { status: 204 }) : json({ id: "c1" })),
    );
    vi.stubGlobal("fetch", fetchMock);
    await getChat("c1");
    await deleteChat("c1");
    await getChat("c1");
    const gets = fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method !== "DELETE");
    expect(gets).toHaveLength(2);
  });
});
