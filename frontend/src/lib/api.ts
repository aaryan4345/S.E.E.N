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
