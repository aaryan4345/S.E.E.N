"use client";

import { useId, useState } from "react";

type Row = { label: string; value: string };

/** Title, optional note, and a chart/table switch so no reading depends on the chart alone. */
export function ChartFrame({
  title,
  note,
  rows,
  labelHeading,
  valueHeading,
  children,
}: {
  title: string;
  note?: React.ReactNode;
  rows: Row[];
  labelHeading: string;
  valueHeading: string;
  children: React.ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  const headingId = useId();
  return (
    <figure aria-labelledby={headingId} className="min-w-0">
      <div className="flex items-baseline justify-between gap-4">
        <h3 id={headingId} className="font-display text-xl font-medium">
          {title}
        </h3>
        <button
          type="button"
          className="shrink-0 text-xs text-ink-muted underline underline-offset-4 hover:text-ink"
          onClick={() => setAsTable((v) => !v)}
          aria-pressed={asTable}
        >
          {asTable ? "Show chart" : "Show table"}
        </button>
      </div>
      {note ? <p className="mt-1 text-sm text-ink-muted">{note}</p> : null}
      <div className="mt-5">
        {asTable ? (
          <div className="max-h-80 overflow-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-ink-muted">
                  <th scope="col" className="py-1.5 pr-4 font-normal">
                    {labelHeading}
                  </th>
                  <th scope="col" className="py-1.5 text-right font-normal">
                    {valueHeading}
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.label} className="border-b border-line/60">
                    <td className="py-1.5 pr-4">{row.label}</td>
                    <td className="py-1.5 text-right font-mono tabular-nums">{row.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          children
        )}
      </div>
    </figure>
  );
}
