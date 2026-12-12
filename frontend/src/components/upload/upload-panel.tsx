"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, getConfig, uploadChat, type PublicConfig, type UploadHandle } from "@/lib/api";
import { formatBytes } from "@/lib/format";

type Phase =
  | { kind: "idle" }
  | { kind: "uploading"; fraction: number }
  | { kind: "processing" }
  | { kind: "done" }
  | { kind: "error"; message: string };

const FALLBACK_MAX_MB = 50;

export function UploadPanel() {
  const router = useRouter();
  const inputId = useId();
  const consentId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const uploadRef = useRef<UploadHandle | null>(null);
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });

  useEffect(() => {
    getConfig().then(setConfig, () => setConfig(null));
    return () => uploadRef.current?.abort();
  }, []);

  const maxMb = config?.max_upload_mb ?? FALLBACK_MAX_MB;
  const busy = phase.kind === "uploading" || phase.kind === "processing" || phase.kind === "done";

  function choose(candidate: File | undefined) {
    setPhase({ kind: "idle" });
    if (!candidate) return;
    if (!candidate.name.toLowerCase().endsWith(".txt")) {
      setFile(null);
      setFileError(
        candidate.name.toLowerCase().endsWith(".zip")
          ? "That's a .zip archive. Unzip it and choose the chat .txt file inside."
          : "Choose the .txt file WhatsApp exported.",
      );
      return;
    }
    if (candidate.size > maxMb * 1024 * 1024) {
      setFile(null);
      setFileError(`That file is ${formatBytes(candidate.size)}; the limit is ${maxMb} MB.`);
      return;
    }
    setFileError(null);
    setFile(candidate);
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (!busy) choose(event.dataTransfer.files[0]);
  }

  async function submit() {
    if (!file || !consent || busy) return;
    setPhase({ kind: "uploading", fraction: 0 });
    const handle = uploadChat(file, (fraction) => {
      // Once every byte is sent, the server is parsing: say so instead of faking progress.
      setPhase(fraction >= 1 ? { kind: "processing" } : { kind: "uploading", fraction });
    });
    uploadRef.current = handle;
    try {
      const chat = await handle.promise;
      setPhase({ kind: "done" });
      router.push(`/chats/${chat.id}`);
    } catch (error) {
      if (error instanceof ApiError && error.category === "aborted") {
        setPhase({ kind: "idle" });
        return;
      }
      setPhase({
        kind: "error",
        message: error instanceof ApiError ? error.message : "The upload failed. Please try again.",
      });
    } finally {
      uploadRef.current = null;
    }
  }

  return (
    <section aria-labelledby="upload-heading" className="anime-panel">
      <div className="p-5 sm:p-7">
      <span className="badge text-signal">Step 1 · Start here</span>
      <h2 id="upload-heading" className="mt-4 font-display text-2xl">
        Upload a chat
      </h2>
      <p className="mt-1 text-sm text-ink-muted">
        In WhatsApp: open the chat → <span className="text-ink">Export chat</span> →{" "}
        <span className="text-ink">Without media</span>.
      </p>

      <div
        onDragOver={(event) => {
          event.preventDefault();
          if (!busy) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`mt-5 rounded-2xl border-2 border-dashed px-4 py-7 text-center transition-colors ${
          dragging ? "border-signal bg-signal/[0.1]" : "border-line bg-paper-sunk"
        }`}
      >
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept=".txt,text/plain"
          className="sr-only"
          disabled={busy}
          onChange={(event) => {
            choose(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
        {file ? (
          <div className="flex flex-col items-center gap-1">
            <p className="max-w-full truncate font-medium" title={file.name}>
              {file.name}
            </p>
            <p className="font-mono text-xs text-ink-muted">{formatBytes(file.size)}</p>
            {!busy && (
              <label
                htmlFor={inputId}
                className="mt-1 cursor-pointer text-sm text-ink-muted underline-offset-4 hover:text-ink hover:underline"
              >
                Choose a different file
              </label>
            )}
          </div>
        ) : (
          <div className="flex flex-col items-center gap-1">
            <p className="font-medium text-ink">Drop your export here</p>
            <label
              htmlFor={inputId}
              className="cursor-pointer text-sm text-signal underline underline-offset-4 focus-within:outline"
            >
              or choose a .txt file
            </label>
            <p className="mt-1 font-mono text-xs text-ink-muted">.txt · up to {maxMb} MB</p>
          </div>
        )}
      </div>
      {fileError && (
        <p role="alert" className="mt-2 text-sm text-error">
          {fileError}
        </p>
      )}

      <div className="mt-5 flex items-start gap-3">
        <input
          id={consentId}
          type="checkbox"
          checked={consent}
          disabled={busy}
          onChange={(event) => setConsent(event.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-[var(--signal)]"
        />
        <label htmlFor={consentId} className="text-sm leading-snug">
          I have permission from the people in this conversation to have it analysed.
        </label>
      </div>

      <div className="mt-5 flex items-center gap-4">
        <Button onClick={submit} disabled={!file || !consent || busy}>
          {phase.kind === "uploading"
            ? "Uploading…"
            : phase.kind === "processing" || phase.kind === "done"
              ? "Reading messages…"
              : "Upload and read"}
        </Button>
        {phase.kind === "uploading" && (
          <Button variant="quiet" onClick={() => uploadRef.current?.abort()}>
            Cancel
          </Button>
        )}
      </div>

      <div aria-live="polite" className="mt-3 min-h-5 text-sm">
        {phase.kind === "uploading" && (
          <div>
            <div
              role="progressbar"
              aria-label="Upload progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(phase.fraction * 100)}
              className="h-4 overflow-hidden border-2 border-ink p-0.5"
            >
              <div className="h-full bg-[image:var(--story)] transition-[width]" style={{ width: `${phase.fraction * 100}%` }} />
            </div>
            <p className="mt-1 font-mono text-xs text-ink-muted">
              Sent {Math.round(phase.fraction * 100)}%
            </p>
          </div>
        )}
        {phase.kind === "processing" && (
          <p className="text-ink-muted">File received. Finding participants and messages…</p>
        )}
        {phase.kind === "error" && (
          <p role="alert" className="text-error">
            {phase.message}
          </p>
        )}
      </div>

      <p className="mt-4 border-t border-line pt-4 text-xs leading-relaxed text-ink-muted">
        The file itself isn&apos;t kept, only the messages read from it, and those are deleted
        automatically
        {config ? ` after ${config.data_retention_days} days` : ""}. You can delete them sooner at
        any time.
      </p>
      </div>
    </section>
  );
}
