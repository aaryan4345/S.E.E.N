import { expect, test, type Page } from "@playwright/test";

type AxeResult = {
  violations: { id: string; impact: string | null; description: string; nodes: { target: string[] }[] }[];
};

async function scanAccessibility(page: Page) {
  await page.addScriptTag({ path: require.resolve("axe-core") });
  const result = await page.evaluate(async () => {
    const axe = (window as unknown as { axe?: { run: (element: Document) => Promise<AxeResult> } }).axe;
    if (!axe) throw new Error("axe-core did not load");
    return axe.run(document);
  });
  expect(result.violations, JSON.stringify(result.violations, null, 2)).toEqual([]);
}

test("uploads a chat, explores each section, works on mobile, and deletes it", async ({ page }) => {
  const pageProblems: string[] = [];
  page.on("pageerror", (error) => pageProblems.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error" && /content security policy/i.test(message.text())) {
      pageProblems.push(`csp: ${message.text()}`);
    }
  });
  const response = await page.goto("/");
  expect(response?.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  await expect(page.getByRole("heading", { name: /your group chat/i })).toBeVisible();
  // Tailwind utilities are present (a build without them falls back to the browser's serif font).
  expect(await page.evaluate(() => getComputedStyle(document.body).fontFamily)).not.toMatch(/^"?Times/);
  await expect(page.getByRole("heading", { name: "Explore your chat" })).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await scanAccessibility(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await scanAccessibility(page);
  await page.emulateMedia({ colorScheme: "light" });

  const chatExport = [
    "4/4/25, 17:00 - Asha: Friday chai at the usual stall.",
    "4/4/25, 17:02 - Ravi: I can bring the cards.",
    "4/4/25, 17:04 - Meena: Saturday works for me.",
  ].join("\n");
  await page.getByLabel("or choose a .txt file").setInputFiles({
    name: "fictional-e2e-chat.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(chatExport),
  });
  await page.getByLabel("I have permission from the people in this conversation to have it analysed.").check();
  await page.getByRole("button", { name: "Upload and read" }).click();
  await expect(page).toHaveURL(/\/chats\/[0-9a-f-]+$/i);
  await expect(page.getByRole("heading", { name: "Who's in it" })).toBeVisible();

  const routes = [
    "Statistics",
    "Conversation map",
    "People",
    "Group",
    "Universe",
    "Wrapped",
    "Lore",
    "Ask AI",
  ];
  for (const tab of routes) {
    await page.getByRole("link", { name: tab, exact: true }).click();
    await expect(page.getByRole("link", { name: tab, exact: true })).toHaveAttribute("aria-current", "page");
    await expect(page.locator("main h2:visible").first()).toBeVisible();
    await scanAccessibility(page);
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.getByRole("link", { name: "Ask AI", exact: true })).toBeInViewport();
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth))
    .toBe(true);
  await page.screenshot({ path: test.info().outputPath("mobile-chat-screen.png"), fullPage: true });

  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await page.getByRole("button", { name: "Delete this chat" }).click();
  const dialog = page.getByRole("dialog", { name: "Delete this chat?" });
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Delete chat" }).click();
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("heading", { name: "Upload a chat" })).toBeVisible();
  expect(pageProblems).toEqual([]);
});
