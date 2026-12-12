import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SystemStatus } from "./system-status";

// Test doubles for the network layer only; the component under test is real.
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const healthy = {
  status: "ok",
  version: "0.1.0",
  environment: "test",
  database: "ok",
  ai_configured: false,
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SystemStatus", () => {
  it("shows a loading state, then real health values", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(healthy)));
    render(<SystemStatus />);

    expect(screen.getByText("Checking…")).toBeInTheDocument();
    expect(await screen.findByText("Connected")).toBeInTheDocument();
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.getByText("Not configured")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith("/api/health", expect.anything());
  });

  it("reports a degraded database from a 503 health response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ ...healthy, status: "degraded", database: "unavailable" }, 503),
      ),
    );
    render(<SystemStatus />);
    expect(await screen.findByText("Unavailable")).toBeInTheDocument();
  });

  it("shows an error with a working retry when the backend is unreachable", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(jsonResponse({ ...healthy, ai_configured: true }));
    vi.stubGlobal("fetch", fetchMock);
    render(<SystemStatus />);

    expect(await screen.findByText("Unreachable")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Configured")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
