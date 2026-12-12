/** Formatting helpers. All UI text is English (en-GB conventions). */

const numberFormat = new Intl.NumberFormat("en-GB");

export const formatNumber = (value: number) => numberFormat.format(value);

/**
 * Parse a naive "YYYY-MM-DDTHH:MM:SS" (exporter's local time) without any timezone shift:
 * the result displays exactly the wall-clock time written in the chat export.
 */
export function parseNaive(value: string): Date {
  const [datePart, timePart = "00:00:00"] = value.split("T");
  const [y, m, d] = datePart.split("-").map(Number);
  const [hh, mm, ss] = timePart.split(":").map((part) => Number.parseInt(part, 10));
  return new Date(y, m - 1, d, hh || 0, mm || 0, ss || 0);
}

const dayFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const timeFormat = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
const dayTimeFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export const formatDay = (date: Date) => dayFormat.format(date);
export const formatTime = (date: Date) => timeFormat.format(date);
export const formatDayTime = (date: Date) => dayTimeFormat.format(date);

export function formatDateRange(firstNaive: string, lastNaive: string): string {
  const first = formatDay(parseNaive(firstNaive));
  const last = formatDay(parseNaive(lastNaive));
  return first === last ? first : `${first} – ${last}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function pluralise(count: number, singular: string, plural = `${singular}s`): string {
  return `${formatNumber(count)} ${count === 1 ? singular : plural}`;
}

const graphemes = new Intl.Segmenter("en", { granularity: "grapheme" });

/**
 * Up to two initials. Combining marks (\p{M}) are kept so scripts such as Devanagari, whose vowel
 * signs and viramas are marks, aren't split mid-word; each initial is a whole grapheme.
 */
export function initials(name: string): string {
  const letters = name
    .replace(/[^\p{L}\p{M}\p{N}\s]/gu, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => (graphemes.segment(word)[Symbol.iterator]().next().value?.segment ?? "").toUpperCase());
  return letters.join("") || "?";
}
