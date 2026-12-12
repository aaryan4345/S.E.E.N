import { describe, expect, it } from "vitest";
import { formatBytes, formatDateRange, initials, parseNaive, pluralise } from "./format";

describe("format helpers", () => {
  it("parses naive timestamps as wall-clock time without timezone shifts", () => {
    const date = parseNaive("2024-03-14T21:05:33");
    expect([date.getFullYear(), date.getMonth(), date.getDate()]).toEqual([2024, 2, 14]);
    expect([date.getHours(), date.getMinutes(), date.getSeconds()]).toEqual([21, 5, 33]);
  });

  it("collapses a single-day range", () => {
    expect(formatDateRange("2024-04-01T08:00:00", "2024-04-01T09:00:00")).toBe("1 Apr 2024");
    expect(formatDateRange("2024-01-02T18:30:12", "2024-01-13T10:05:00")).toBe(
      "2 Jan 2024 – 13 Jan 2024",
    );
  });

  it("builds initials from names with emoji, punctuation and non-Latin scripts", () => {
    expect(initials("Riya Kapoor")).toBe("RK");
    expect(initials("🌸 Zoë 🌸")).toBe("Z");
    expect(initials("O'Brien, Sean")).toBe("OB");
    expect(initials("अनन्या")).toBe("अ");
    expect(initials("🚀")).toBe("?");
  });

  it("formats sizes and plurals", () => {
    expect(formatBytes(691)).toBe("691 B");
    expect(formatBytes(30 * 1024 * 1024)).toBe("30.0 MB");
    expect(pluralise(1, "message")).toBe("1 message");
    expect(pluralise(1200, "person", "people")).toBe("1,200 people");
  });
});
