export function StatTile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="pop-soft border-t border-line pt-3">
      <dt className="text-sm text-ink-muted">{label}</dt>
      <dd className="mt-1 font-display text-3xl font-medium tabular-nums">{value}</dd>
      {note ? <dd className="mt-1 text-xs text-ink-muted">{note}</dd> : null}
    </div>
  );
}
