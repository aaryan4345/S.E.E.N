import type { Job } from "@/lib/api";

export function AnalysisProgress({
  job,
  title = "Building the conversation map",
  note = "This usually takes under a minute for small chats and a few minutes for long ones.",
}: {
  job: Job;
  title?: string;
  note?: string;
}) {
  const total = Math.max(job.progress_total, 1);
  const fraction = job.status === "queued" ? 0 : Math.min(job.progress_done / total, 1);
  return (
    <section aria-labelledby="progress-heading" className="max-w-2xl py-6">
      <h2 id="progress-heading" className="font-display text-headline font-medium">
        {title}
      </h2>
      <p className="mt-3 text-ink-muted" aria-live="polite">
        {job.status === "queued" ? "Waiting for the analysis to start" : job.step_label}
      </p>
      <div
        role="progressbar"
        aria-label="Analysis progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={job.status === "queued" ? 0 : job.progress_done}
        className="mt-5 h-1.5 overflow-hidden rounded-full bg-line"
      >
        <div className="h-full rounded-full bg-signal transition-[width] duration-500" style={{ width: `${fraction * 100}%` }} />
      </div>
      <p className="mt-3 font-mono text-xs text-ink-muted">
        {job.status === "queued"
          ? "Queued"
          : `Step ${Math.min(job.progress_done + 1, total)} of ${total}`}
      </p>
      <p className="mt-6 text-sm text-ink-muted">
        {note} You can leave this page: the analysis keeps running and the result is saved.
      </p>
    </section>
  );
}
