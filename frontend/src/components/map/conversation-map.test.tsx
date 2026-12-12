import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatContext } from "@/components/chats/chat-context";
import type { ChatDetail, IntelligenceState } from "@/lib/api";
import { ConversationMap } from "./conversation-map";

// TEST DOUBLES: the network layer only. Components under test are real.
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const chat = {
  id: "c1",
  title: "Test group",
  participants: [
    { id: "p1", display_name: "Asha", message_count: 3 },
    { id: "p2", display_name: "Ben", message_count: 2 },
  ],
} as unknown as ChatDetail;

function renderMap() {
  const names = new Map(chat.participants.map((p) => [p.id, p.display_name]));
  return render(
    <ChatContext.Provider
      value={{
        chatId: chat.id,
        chat,
        nameOf: (id) => (id ? (names.get(id) ?? id) : "WhatsApp"),
      }}
    >
      <ConversationMap />
    </ChatContext.Provider>,
  );
}

const notStarted: IntelligenceState = {
  status: "not_started",
  ai_available: true,
  ai_consent_at: null,
  job: null,
  result: null,
};

const job = {
  id: "j1",
  kind: "conversation_intelligence",
  status: "running" as const,
  progress_done: 1,
  progress_total: 3,
  step_label: "Gemini's free-tier rate limit was reached. Retrying in 20 s",
  error_category: null,
  error_message: null,
  created_at: "2026-01-01T00:00:00Z",
  started_at: "2026-01-01T00:00:01Z",
  finished_at: null,
};

afterEach(() => vi.unstubAllGlobals());

describe("ConversationMap", () => {
  it("requires explicit consent and states the free-tier data use before starting", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url === "/api/config")
        return Promise.resolve(
          jsonResponse({
            max_upload_mb: 50,
            data_retention_days: 7,
            ai_configured: true,
            ai_tier: "free",
          }),
        );
      if (init?.method === "POST")
        return Promise.resolve(
          jsonResponse(
            {
              ...notStarted,
              status: "queued",
              ai_consent_at: "x",
              job: { ...job, status: "queued" },
            },
            202,
          ),
        );
      return Promise.resolve(jsonResponse(notStarted));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderMap();

    expect(
      await screen.findByText(/Google may use the content it receives/),
    ).toBeInTheDocument();
    const button = screen.getByRole("button", {
      name: "Build the conversation map",
    });
    expect(button).toBeDisabled();

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(button);

    expect(
      await screen.findByText("Waiting for the analysis to start"),
    ).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(
      ([, init]) => init?.method === "POST",
    );
    expect(post?.[1]?.body).toBe(JSON.stringify({ consent: true }));
  });

  it("shows the real step label, including rate-limit waits", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({
          ...notStarted,
          status: "running",
          ai_consent_at: "x",
          job,
        }),
      ),
    );
    renderMap();
    expect(
      await screen.findByText(/rate limit was reached. Retrying in 20 s/),
    ).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "1",
    );
  });

  it("shows the failure message and offers a retry without asking for consent again", async () => {
    const failed = {
      ...job,
      status: "failed" as const,
      error_category: "quota_exhausted",
      error_message: "Daily quota used up.",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({
          ...notStarted,
          status: "failed",
          ai_consent_at: "x",
          job: failed,
        }),
      ),
    );
    renderMap();
    expect(await screen.findByText("Daily quota used up.")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  });

  it("renders results with the real evidence messages behind each point", async () => {
    const ready: IntelligenceState = {
      status: "ready",
      ai_available: true,
      ai_consent_at: "x",
      job: null,
      result: {
        artifact_id: "a1",
        created_at: "2026-01-02T00:00:00Z",
        model_id: "gemini-test",
        prompt_version: "conversation_intelligence_v1",
        parts: 1,
        data: {
          overview: "A small group planning trips.",
          topics: [
            {
              label: "Trips",
              description: "Planning weekend trips.",
              message_ids: ["m1", "m2"],
            },
          ],
          incidents: [],
          running_jokes: [],
          references: [],
          nicknames: [
            {
              nickname: "Captain",
              participant_id: "p1",
              description: "Asha leads plans.",
              message_ids: ["m2"],
            },
          ],
          traditions: [],
          interaction_patterns: [],
          periods: [],
          uncertainties: [],
        },
        evidence: {
          m1: {
            id: "m1",
            participant_id: "p1",
            sent_at: "2025-03-01T10:00:00",
            kind: "text",
            text: "Goa this weekend?",
          },
          m2: {
            id: "m2",
            participant_id: "p2",
            sent_at: "2025-03-02T11:00:00",
            kind: "text",
            text: "Yes captain",
          },
        },
      },
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(ready)));
    renderMap();
    expect(
      await screen.findByText("A small group planning trips."),
    ).toBeInTheDocument();
    expect(screen.getByText("AI interpretation")).toBeInTheDocument();
    expect(screen.getByText("for Asha")).toBeInTheDocument();
    await userEvent.click(screen.getByText(/2 messages from 2 days/));
    expect(screen.getByText("Goa this weekend?")).toBeVisible();
  });
});
