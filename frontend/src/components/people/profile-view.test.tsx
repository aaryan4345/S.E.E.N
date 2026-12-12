import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatContext } from "@/components/chats/chat-context";
import type { ChatDetail, ProfileState } from "@/lib/api";
import { ProfileView } from "./profile-view";

// TEST DOUBLES: the network layer only. Components under test are real.
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const chat = {
  id: "c1",
  participants: [
    { id: "p1", display_name: "Asha", message_count: 30 },
    { id: "p2", display_name: "Ben", message_count: 20 },
  ],
} as unknown as ChatDetail;

function renderView() {
  const names = new Map(chat.participants.map((p) => [p.id, p.display_name]));
  return render(
    <ChatContext.Provider
      value={{
        chatId: "c1",
        chat,
        nameOf: (id) => (id ? (names.get(id) ?? id) : "WhatsApp"),
      }}
    >
      <ProfileView participantId="p1" />
    </ChatContext.Provider>,
  );
}

const claim = { text: "Plans every outing.", observation_ids: ["o1"] };
const base: ProfileState = {
  participant_id: "p1",
  display_name: "Asha",
  eligible: true,
  unavailable_reason: null,
  status: "not_started",
  job: null,
  config: {
    tone: "unfiltered",
    depth: "deep",
    roast: "high",
    character_matching: "balanced",
  },
  measured: null,
  observations: null,
  observations_dropped: {},
  frequency_adjustments: 0,
  profile: null,
  matches: null,
  roasts: null,
  evidence: {},
};
const ready: ProfileState = {
  ...base,
  status: "ready",
  measured: {
    id: "p1",
    messages: 30,
    share: 0.6,
    words: 300,
    avg_words: 10,
    media: 0,
    deleted: 0,
    edited: 0,
    emoji: 2,
    questions: 5,
    links: 0,
    active_days: 9,
    first_message_at: null,
    last_message_at: null,
    busiest_hour: 19,
    conversations_started: 7,
    replies: 12,
    median_reply_minutes: 4,
  },
  observations: [
    {
      id: "o1",
      category: "conversation_habits",
      title: "The weekend planner",
      observation: "Proposes plans.",
      explanation: "Nobody else does.",
      context: "Fridays.",
      frequency: "recurring",
      message_ids: ["m3"],
      evidence_strength: "strong",
      confidence: "high",
      alternative_interpretation: "Maybe just free on Fridays.",
      verdict: "VALID",
      qa_reason: "Supported.",
    },
  ],
  observations_dropped: { UNSUPPORTED: 2 },
  profile: {
    archetype: "The Chai Scheduler",
    title: "Keeper of the Weekend",
    signature_sentence: "If there is a plan, Asha made it.",
    narrative: ["Asha runs the calendar."],
    narrative_observation_ids: ["o1"],
    signature_traits: [
      { name: "Planner", explanation: "Sets times.", observation_ids: ["o1"] },
    ],
    communication_fingerprint: claim,
    humour_profile: claim,
    conversation_habits: [],
    distinctive_behaviours: [],
    contradictions: [],
    topic_behaviour: [],
    group_role: claim,
    strengths: [],
    blind_spots: [],
    changes_over_time: null,
  },
  matches: [
    {
      slot: "best",
      character_id: "leslie_knope",
      fit: "uncanny",
      headline: "Binder energy",
      similarities: [claim],
      differences: [claim],
      character: {
        id: "leslie_knope",
        name: "Leslie Knope",
        work: "Parks and Recreation",
        medium: "sitcom",
        villain: false,
        traits: [],
      },
    },
  ],
  roasts: {
    items: [
      {
        id: "r1",
        category: "humour",
        text: "Schedules spontaneity.",
        observation_ids: ["o1"],
      },
    ],
    variant: 0,
    dropped: {},
  },
  evidence: {
    m3: {
      id: "m3",
      participant_id: "p1",
      sent_at: "2025-03-07T18:00:00",
      kind: "text",
      text: "chai at 5?",
    },
  },
};

afterEach(() => vi.unstubAllGlobals());

describe("ProfileView", () => {
  it("points to the conversation map when it is required", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({
            ...base,
            unavailable_reason:
              "Build the conversation map first: personality profiles build on it.",
          }),
        ),
    );
    renderView();
    expect(
      await screen.findByRole("link", { name: "Go to the conversation map" }),
    ).toHaveAttribute("href", "/chats/c1/map");
    expect(
      screen.queryByRole("button", { name: /Build/ }),
    ).not.toBeInTheDocument();
  });

  it("shows real progress while the profile is being built", async () => {
    const job = {
      id: "j1",
      kind: "participant_profile",
      status: "running",
      progress_done: 2,
      progress_total: 6,
      step_label: "Checking every observation against the messages",
      error_category: null,
      error_message: null,
      created_at: "x",
      started_at: "x",
      finished_at: null,
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(jsonResponse({ ...base, status: "running", job })),
    );
    renderView();
    expect(
      await screen.findByText(
        "Checking every observation against the messages",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Getting to know Asha" }),
    ).toBeInTheDocument();
  });

  it("renders the profile with labels, measured numbers and real evidence", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(ready)));
    renderView();
    expect(
      await screen.findByRole("heading", { name: "The Chai Scheduler" }),
    ).toBeInTheDocument();
    expect(screen.getByText("AI interpretation")).toBeInTheDocument();
    expect(screen.getByText("Measured")).toBeInTheDocument();
    expect(screen.getByText("Fiction · for fun")).toBeInTheDocument();
    expect(screen.getByText("60%")).toBeInTheDocument();
    expect(screen.getByText("Leslie Knope")).toBeInTheDocument();
    expect(screen.getByText(/2 observations were removed/)).toBeInTheDocument();
    const traits = screen
      .getByRole("heading", { name: "Signature traits" })
      .closest("section")!;
    await userEvent.click(within(traits).getByText("Why we think this"));
    await userEvent.click(within(traits).getByText(/1 message/));
    expect(within(traits).getByText("chai at 5?")).toBeVisible();
  });

  it("changing the roast level only asks for roasts at that level", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (init?.method === "POST")
        return Promise.resolve(
          jsonResponse({ ...ready, roasts: null, status: "queued" }, 202),
        );
      return Promise.resolve(
        jsonResponse(
          url.includes("roast=light")
            ? { ...ready, roasts: null, status: "not_started" }
            : ready,
        ),
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    renderView();
    await screen.findByText("Schedules spontaneity.");
    await userEvent.click(screen.getByLabelText("Light"));
    await userEvent.click(
      await screen.findByRole("button", { name: "Write light roasts" }),
    );
    const post = fetchMock.mock.calls.find(
      ([, init]) => init?.method === "POST",
    )!;
    expect(post[0]).toBe("/api/chats/c1/people/p1/profile");
    expect(post[1]?.body).toBe(JSON.stringify({ config: { roast: "light" } }));
  });
});
