import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { ShareSafePrint } from "./share-safe-print";

afterEach(() => vi.restoreAllMocks());

it("opens the browser print dialog and explains what the share copy excludes", async () => {
  const user = userEvent.setup();
  const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
  render(<ShareSafePrint />);

  await user.click(screen.getByRole("button", { name: "Print or save quote-free view" }));

  expect(print).toHaveBeenCalledOnce();
  expect(
    screen.getByRole("button", { description: /Message evidence and signature phrases are left out/ }),
  ).toBeTruthy();
});
