import { describe, expect, it } from "vitest";
import { axisFormatter, niceTicks } from "./scale";

describe("niceTicks", () => {
  it("rounds the axis top up to a clean step", () => {
    expect(niceTicks(87)).toEqual([0, 20, 40, 60, 80, 100]);
    expect(niceTicks(3)).toEqual([0, 1, 2, 3]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });

  it("uses compact labels only when the axis reaches 10,000", () => {
    expect(axisFormatter(5000)(2000)).toBe("2,000");
    expect(axisFormatter(20000)(15000)).toBe("15K");
  });
});

describe("niceTicks for counts", () => {
  it("never uses fractional steps", () => {
    expect(niceTicks(1)).toEqual([0, 1]);
    expect(niceTicks(4321)).toEqual([0, 1000, 2000, 3000, 4000, 5000]);
  });
});
