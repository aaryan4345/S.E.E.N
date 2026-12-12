import { formatNumber } from "@/lib/format";

export type BarRow = { key: string; label: string; value: number; detail?: string };

/** Horizontal single-series bars with the value at each bar's tip. Rows are the table. */
export function BarList({ rows, unit }: { rows: BarRow[]; unit: string }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">{unit} by person</caption>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key} className="border-b border-line last:border-0">
            <th scope="row" className="w-1/3 max-w-40 truncate py-2.5 pr-4 text-left font-normal">
              {row.label}
            </th>
            <td className="py-2.5">
              <div className="flex items-center gap-2" title={row.detail}>
                <span
                  aria-hidden="true"
                  className="block h-3 rounded-r-[4px] bg-ink-muted"
                  style={{ width: `${(row.value / max) * 80}%`, minWidth: row.value > 0 ? 2 : 0 }}
                />
                <span className="font-mono text-xs tabular-nums text-ink">{formatNumber(row.value)}</span>
              </div>
              {row.detail ? <span className="sr-only">{row.detail}</span> : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
