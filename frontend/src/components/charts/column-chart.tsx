"use client";

import { useState } from "react";
import { axisFormatter, niceTicks } from "@/components/charts/scale";
import { ChartFrame } from "@/components/charts/chart-frame";
import { formatNumber } from "@/lib/format";

export type Column = { key: string; label: string; tick?: string; value: number };

/**
 * Single-series column chart. Thin columns (max 24px) with 4px rounded tops on one baseline,
 * hairline gridlines at rounded values, the peak in the accent colour, and a tooltip on hover or
 * keyboard focus. The table view carries every value.
 */
export function ColumnChart({
  title,
  note,
  data,
  unit,
  labelHeading,
  height = 180,
}: {
  title: string;
  note?: React.ReactNode;
  labelHeading: string;
  data: Column[];
  unit: [singular: string, plural: string];
  height?: number;
}) {
  const [active, setActive] = useState<number | null>(null);
  const max = Math.max(0, ...data.map((d) => d.value));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1];
  const fmt = axisFormatter(top);
  const peak = data.findIndex((d) => d.value === max && max > 0);
  const describe = (d: Column) => `${formatNumber(d.value)} ${d.value === 1 ? unit[0] : unit[1]}`;

  return (
    <ChartFrame
      title={title}
      note={note}
      labelHeading={labelHeading}
      valueHeading={unit[1][0].toUpperCase() + unit[1].slice(1)}
      rows={data.map((d) => ({ label: d.label, value: formatNumber(d.value) }))}
    >
      <div className="flex gap-2">
        <div className="relative w-10 shrink-0 font-mono text-[10px] text-ink-muted" style={{ height }}>
          {ticks.map((t) => (
            <span
              key={t}
              className="absolute right-0 translate-y-1/2 tabular-nums"
              style={{ bottom: `${(t / top) * 100}%` }}
            >
              {fmt(t)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div className="relative" style={{ height }} onMouseLeave={() => setActive(null)}>
            {ticks.map((t) => (
              <div
                key={t}
                aria-hidden="true"
                className="absolute inset-x-0 border-t border-line"
                style={{ bottom: `${(t / top) * 100}%` }}
              />
            ))}
            <div className="absolute inset-0 flex items-end gap-[2px]">
              {data.map((d, i) => (
                <button
                  key={d.key}
                  type="button"
                  className="group relative flex h-full min-w-0 flex-1 items-end justify-center outline-none"
                  aria-label={`${d.label}: ${describe(d)}`}
                  onMouseEnter={() => setActive(i)}
                  onFocus={() => setActive(i)}
                  onBlur={() => setActive(null)}
                >
                  <span
                    className={`block w-full max-w-6 rounded-t-[4px] ${
                      i === peak ? "bg-[#db2777]" : "bg-[#9f7aea]"
                    } ${active === i ? "opacity-100" : active === null ? "opacity-100" : "opacity-60"} group-focus-visible:ring-2 group-focus-visible:ring-ink`}
                    style={{ height: `${(d.value / top) * 100}%`, minHeight: d.value > 0 ? 2 : 0 }}
                  />
                </button>
              ))}
            </div>
            {active !== null ? (
              <div
                role="status"
                className="pointer-events-none absolute z-10 -translate-x-1/2 whitespace-nowrap rounded-md border border-line bg-paper-raised px-2.5 py-1.5 text-xs shadow-sm"
                style={{
                  left: `${((active + 0.5) / data.length) * 100}%`,
                  bottom: `calc(${(data[active].value / top) * 100}% + 8px)`,
                }}
              >
                <span className="text-ink-muted">{data[active].label}</span>{" "}
                <span className="font-medium tabular-nums">{describe(data[active])}</span>
              </div>
            ) : null}
          </div>
          <div className="relative mt-2 h-4 font-mono text-[10px] text-ink-muted" aria-hidden="true">
            {data.map((d, i) =>
              d.tick ? (
                <span
                  key={d.key}
                  className="absolute -translate-x-1/2 whitespace-nowrap"
                  style={{ left: `${((i + 0.5) / data.length) * 100}%` }}
                >
                  {d.tick}
                </span>
              ) : null,
            )}
          </div>
        </div>
      </div>
    </ChartFrame>
  );
}
