/**
 * Typed client for the backend API. All requests go to same-origin `/api/*`, which Next.js
 * proxies to the FastAPI backend (see next.config.ts), so session cookies stay first-party.
 */

export type HealthResponse = {
  status: "ok" | "degraded";
  version: string;
  environment: string;
  database: "ok" | "unavailable";
  ai_configured: boolean;
};

type ErrorEnvelope = {
  error?: { category?: string; message?: string; request_id?: string };
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly category: string,
    readonly status: number,
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function parseError(response: Response): Promise<ApiError> {
  let envelope: ErrorEnvelope = {};
  try {
    envelope = (await response.json()) as ErrorEnvelope;
  } catch {
    // Non-JSON error (e.g. the proxy could not reach the backend).
  }
  const error = envelope.error;
  return new ApiError(
    error?.message ?? "The server could not be reached.",
    error?.category ?? (response.status >= 500 ? "service_unavailable" : "http_error"),
    response.status,
    error?.request_id,
  );
}

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      credentials: "same-origin",
      headers: { Accept: "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("The server could not be reached.", "network_error", 0);
  }
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as T;
}

/** Health is meaningful even when degraded (HTTP 503), so read the body in both cases. */
export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  let response: Response;
  try {
    response = await fetch("/api/health", { signal, cache: "no-store" });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("The server could not be reached.", "network_error", 0);
  }
  if (response.status === 503) {
    try {
      return (await response.json()) as HealthResponse;
    } catch {
      throw await parseError(response);
    }
  }
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as HealthResponse;
}

// ---- Chats -------------------------------------------------------------------------------------

export type PublicConfig = {
  max_upload_mb: number;
  data_retention_days: number;
  ai_configured: boolean;
};

export type ChatType = "group" | "direct";
export type MessageKind =
  | "text"
  | "media"
  | "deleted"
  | "poll"
  | "location"
  | "contact"
  | "call"
  | "system";

export type ChatSummary = {
  id: string;
  title: string;
  chat_type: ChatType;
  source_format: string;
  message_count: number;
  participant_message_count: number;
  participant_count: number;
  /** Exporter's local time as written in the file (no timezone). */
  first_message_at: string;
  last_message_at: string;
  created_at: string;
  expires_at: string;
};

export type Participant = { id: string; display_name: string; message_count: number };
export type ParseWarning = { code: string; message: string; count: number };

export type ChatDetail = ChatSummary & {
  participants: Participant[];
  warnings: ParseWarning[];
  kind_counts: Partial<Record<MessageKind, number>>;
};

export type ChatMessage = {
  id: string;
  sent_at: string;
  participant_id: string | null;
  kind: MessageKind;
  text: string;
  is_edited: boolean;
};

export type MessagePage = { items: ChatMessage[]; next_after: number | null };

export const getConfig = () => apiGet<PublicConfig>("/config");
export const listChats = () => apiGet<{ items: ChatSummary[] }>("/chats");
export const getChat = (chatId: string) => apiGet<ChatDetail>(`/chats/${encodeURIComponent(chatId)}`);

export function getMessages(
  chatId: string,
  options: { after?: number; limit?: number; participant?: string | null } = {},
): Promise<MessagePage> {
  const query = new URLSearchParams();
  if (options.after !== undefined) query.set("after", String(options.after));
  if (options.limit !== undefined) query.set("limit", String(options.limit));
  if (options.participant) query.set("participant", options.participant);
  return apiGet<MessagePage>(`/chats/${encodeURIComponent(chatId)}/messages?${query}`);
}

export async function apiDelete(path: string): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { method: "DELETE", credentials: "same-origin" });
  } catch {
    throw new ApiError("The server could not be reached.", "network_error", 0);
  }
  if (!response.ok) throw await parseError(response);
}

export const deleteChat = (chatId: string) => apiDelete(`/chats/${encodeURIComponent(chatId)}`);
export const deleteAllMyData = () => apiDelete("/me");

export type UploadHandle = { promise: Promise<ChatDetail>; abort: () => void };

/**
 * Upload a raw .txt export. Uses XMLHttpRequest because fetch() cannot report upload progress;
 * `onProgress` receives the real fraction of bytes sent (0–1).
 */
export function uploadChat(file: File, onProgress: (fraction: number) => void): UploadHandle {
  const xhr = new XMLHttpRequest();
  const promise = new Promise<ChatDetail>((resolve, reject) => {
    xhr.open("POST", "/api/chats?consent=true");
    xhr.setRequestHeader("Content-Type", "text/plain");
    xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      const body = xhr.response as (ChatDetail & ErrorEnvelope) | null;
      if (xhr.status === 201 && body) {
        resolve(body);
        return;
      }
      const error = body?.error;
      reject(
        new ApiError(
          error?.message ??
            (xhr.status === 413
              ? "The file is too large."
              : "The upload failed. Please try again."),
          error?.category ?? "http_error",
          xhr.status,
          error?.request_id,
        ),
      );
    };
    xhr.onerror = () => reject(new ApiError("The server could not be reached.", "network_error", 0));
    xhr.onabort = () => reject(new ApiError("Upload cancelled.", "aborted", 0));
    xhr.send(file);
  });
  return { promise, abort: () => xhr.abort() };
}
