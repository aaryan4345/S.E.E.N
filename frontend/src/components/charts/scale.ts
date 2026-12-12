/**
 * Evenly spaced axis ticks from 0: the smallest step of 1, 2 or 5 × 10^n (never below 1, since
 * every chart here plots counts) that covers `max` in at most `target + 1` intervals.
 */
export function niceTicks(max: number, target = 4): number[] {
  if (max <= 0) return [0, 1];
  const power = 10 ** Math.floor(Math.log10(max / target));
  const candidates = [1, 2, 5, 10, 20].map((m) => Math.max(1, m * power));
  const step = candidates.find((s) => Math.ceil(max / s) <= target + 1) ?? candidates[candidates.length - 1];
  const intervals = Math.ceil(max / step);
  return Array.from({ length: intervals + 1 }, (_, i) => i * step);
}

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const full = new Intl.NumberFormat("en-GB");

/** Axis labels: in full under 10,000, compact above (one style per axis). */
export function axisFormatter(top: number): (value: number) => string {
  return top >= 10_000 ? (v) => compact.format(v) : (v) => full.format(v);
}
