import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadPanel } from "./upload-panel";

// Test doubles: router and network only. The component itself is real.
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ max_upload_mb: 1, data_retention_days: 3, ai_configured: false }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  push.mockReset();
});

function fileInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('input[type="file"]');
  if (!input) throw new Error("file input missing");
  return input;
}

describe("UploadPanel", () => {
  it("shows limits from the server config", async () => {
    render(<UploadPanel />);
    expect(await screen.findByText(/up to 1 MB/)).toBeInTheDocument();
    expect(screen.getByText(/after 3 days/)).toBeInTheDocument();
  });

  it("requires both a file and consent before uploading", async () => {
    const user = userEvent.setup();
    render(<UploadPanel />);
    const button = screen.getByRole("button", { name: "Upload and read" });
    expect(button).toBeDisabled();

    await user.upload(fileInput(), new File(["12/03/2024, 10:00 - A: hi\n"], "chat.txt", { type: "text/plain" }));
    expect(screen.getByText("chat.txt")).toBeInTheDocument();
    expect(button).toBeDisabled();

    await user.click(screen.getByRole("checkbox"));
    expect(button).toBeEnabled();
  });

  it("rejects zip archives and other file types with guidance", async () => {
    const user = userEvent.setup({ applyAccept: false });
    render(<UploadPanel />);
    await user.upload(fileInput(), new File(["PK"], "WhatsApp Chat.zip"));
    expect(screen.getByRole("alert")).toHaveTextContent("Unzip it");
    await user.upload(fileInput(), new File(["x"], "photo.jpg"));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose the .txt file");
  });

  it("rejects files over the configured limit before uploading", async () => {
    const user = userEvent.setup();
    render(<UploadPanel />);
    await screen.findByText(/up to 1 MB/);
    const big = new File([new Uint8Array(1024 * 1024 + 1)], "big.txt", { type: "text/plain" });
    await user.upload(fileInput(), big);
    expect(screen.getByRole("alert")).toHaveTextContent("the limit is 1 MB");
  });
});
