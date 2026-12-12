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
    error?.category ??
      (response.status >= 500 ? "service_unavailable" : "http_error"),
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

// --- Session cache for data that never changes after upload -----------------------------------
// A chat's details, measured statistics and messages are fixed once the export is read, so each
// is fetched once per page session: revisiting a tab is instant and concurrent callers share one
// request. Anything that tracks AI progress is never cached. Failed requests, and answers that
// say "not ready yet", are dropped so the next call asks again. Deleting a chat clears its entries.
const sessionCache = new Map<string, Promise<unknown>>();

function cachedGet<T>(path: string, keep: (value: T) => boolean = () => true): Promise<T> {
  const hit = sessionCache.get(path) as Promise<T> | undefined;
  if (hit) return hit;
  const request = apiGet<T>(path).then(
    (value) => {
      if (!keep(value)) sessionCache.delete(path);
      return value;
    },
    (error: unknown) => {
      sessionCache.delete(path);
      throw error;
    },
  );
  sessionCache.set(path, request);
  return request;
}

/** Forget cached data for one chat (or everything), e.g. after it is deleted. */
export function forgetCached(chatId?: string): void {
  if (chatId === undefined) {
    sessionCache.clear();
    return;
  }
  const prefix = `/chats/${encodeURIComponent(chatId)}`;
  for (const key of [...sessionCache.keys()]) {
    if (key === prefix || key.startsWith(`${prefix}/`)) sessionCache.delete(key);
  }
}

/** Health is meaningful even when degraded (HTTP 503), so read the body in both cases. */
export async function fetchHealth(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  let response: Response;
  try {
    response = await fetch("/api/health", { signal, cache: "no-store" });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError")
      throw cause;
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
  ai_tier: "free" | "paid";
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

export type Participant = {
  id: string;
  display_name: string;
  message_count: number;
};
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
export const getChat = (chatId: string) =>
  cachedGet<ChatDetail>(`/chats/${encodeURIComponent(chatId)}`);

/** Messages per page in the Overview's message browser (also used to prefetch the first page). */
export const MESSAGE_PAGE_SIZE = 100;

export function getMessages(
  chatId: string,
  options: { after?: number; limit?: number; participant?: string | null } = {},
): Promise<MessagePage> {
  const query = new URLSearchParams();
  if (options.after !== undefined) query.set("after", String(options.after));
  if (options.limit !== undefined) query.set("limit", String(options.limit));
  if (options.participant) query.set("participant", options.participant);
  return cachedGet<MessagePage>(`/chats/${encodeURIComponent(chatId)}/messages?${query}`);
}

export async function apiDelete(path: string): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: "DELETE",
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError("The server could not be reached.", "network_error", 0);
  }
  if (!response.ok) throw await parseError(response);
}

export const deleteChat = (chatId: string) =>
  apiDelete(`/chats/${encodeURIComponent(chatId)}`).finally(() => forgetCached(chatId));
export const deleteAllMyData = () => apiDelete("/me").finally(() => forgetCached());

export type UploadHandle = { promise: Promise<ChatDetail>; abort: () => void };

/**
 * Upload a raw .txt export. Uses XMLHttpRequest because fetch() cannot report upload progress;
 * `onProgress` receives the real fraction of bytes sent (0–1).
 */
export function uploadChat(
  file: File,
  onProgress: (fraction: number) => void,
): UploadHandle {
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
    xhr.onerror = () =>
      reject(
        new ApiError("The server could not be reached.", "network_error", 0),
      );
    xhr.onabort = () => reject(new ApiError("Upload cancelled.", "aborted", 0));
    xhr.send(file);
  });
  return { promise, abort: () => xhr.abort() };
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server could not be reached.", "network_error", 0);
  }
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as T;
}

// --- Statistics (measured, computed by the backend) -------------------------------------

export type DayCount = { day: string; count: number };
export type EmojiCount = { emoji: string; count: number };
export type Phrase = {
  phrase: string;
  messages: number;
  distinct_days: number;
  top_participant: string;
  top_share: number;
  first_message_id: string;
};
export type ParticipantStats = {
  id: string;
  messages: number;
  share: number;
  words: number;
  avg_words: number;
  media: number;
  deleted: number;
  edited: number;
  emoji: number;
  questions: number;
  links: number;
  active_days: number;
  first_message_at: string | null;
  last_message_at: string | null;
  busiest_hour: number | null;
  conversations_started: number;
  replies: number;
  median_reply_minutes: number | null;
};
export type ChatAnalytics = {
  version: string;
  conversation_gap_minutes: number;
  totals: {
    messages: number;
    participant_messages: number;
    words: number;
    kind_counts: Record<string, number>;
    edited: number;
    active_days: number;
    span_days: number;
    first_at: string | null;
    last_at: string | null;
    messages_per_active_day: number;
    longest_daily_streak: number;
    conversations: number;
  };
  participants: ParticipantStats[];
  by_month: {
    month: string;
    total: number;
    by_participant: Record<string, number>;
  }[];
  by_day: DayCount[];
  by_hour: number[];
  by_hour_participant: Record<string, number[]>;
  by_weekday: number[];
  busiest_day: DayCount | null;
  longest_conversation: {
    start_id: string;
    end_id: string;
    start_at: string;
    messages: number;
    participants: number;
    duration_minutes: number;
  } | null;
  longest_silences: {
    before_id: string;
    after_id: string;
    start_at: string;
    end_at: string;
    days: number;
  }[];
  reply_pairs: { replier: string; replied_to: string; count: number }[];
  top_emoji: EmojiCount[];
  emoji_by_participant: Record<string, EmojiCount[]>;
  recurring_phrases: Phrase[];
  signature_phrases: Record<string, Phrase[]>;
};

/** Large chats are measured in the background: the API answers 202 "computing" until ready. */
export type StatsPending = { status: "computing"; message_count: number };
export const isStatsPending = (value: ChatAnalytics | StatsPending): value is StatsPending =>
  "status" in value && value.status === "computing";
export const getStats = (chatId: string) =>
  cachedGet<ChatAnalytics | StatsPending>(
    `/chats/${encodeURIComponent(chatId)}/stats`,
    (value) => !isStatsPending(value),
  );

// --- Stage 1: conversation map (AI interpretation with evidence) ------------------------

export type Job = {
  id: string;
  kind: string;
  status: "queued" | "running" | "succeeded" | "failed";
  progress_done: number;
  progress_total: number;
  step_label: string;
  error_category: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

type Cited = { message_ids: string[] };
export type ConversationIntelligence = {
  overview: string;
  topics: (Cited & { label: string; description: string })[];
  incidents: (Cited & { title: string; description: string })[];
  running_jokes: (Cited & {
    title: string;
    description: string;
    origin_message_id: string;
  })[];
  references: (Cited & { name: string; description: string })[];
  nicknames: (Cited & {
    nickname: string;
    participant_id: string | null;
    description: string;
  })[];
  traditions: (Cited & { title: string; description: string })[];
  interaction_patterns: (Cited & {
    description: string;
    participant_ids: string[];
  })[];
  periods: {
    label: string;
    description: string;
    start_message_id: string;
    end_message_id: string;
  }[];
  uncertainties: string[];
};
export type EvidenceMessage = {
  id: string;
  participant_id: string | null;
  sent_at: string;
  kind: MessageKind;
  text: string;
};
export type IntelligenceState = {
  status: "not_started" | "queued" | "running" | "failed" | "ready";
  ai_available: boolean;
  ai_consent_at: string | null;
  job: Job | null;
  result: {
    artifact_id: string;
    created_at: string;
    model_id: string;
    prompt_version: string;
    parts: number;
    data: ConversationIntelligence;
    evidence: Record<string, EvidenceMessage>;
  } | null;
};

export const getIntelligence = (chatId: string) =>
  apiGet<IntelligenceState>(
    `/chats/${encodeURIComponent(chatId)}/intelligence`,
  );
export const startIntelligence = (chatId: string, consent: boolean) =>
  apiPost<IntelligenceState>(
    `/chats/${encodeURIComponent(chatId)}/intelligence`,
    { consent },
  );

// --- Phase 5: people and personality profiles -------------------------------------------

export type AnalysisStatus =
  "not_started" | "queued" | "running" | "failed" | "ready";
export type RoastLevel = "light" | "medium" | "high";
export type AnalysisConfig = {
  tone: "analytical" | "comedic" | "balanced" | "unfiltered";
  depth: "quick" | "deep" | "extreme";
  roast: RoastLevel;
  character_matching: "accurate" | "balanced" | "comedic";
};

export type PersonSummary = {
  id: string;
  display_name: string;
  message_count: number;
  text_messages: number;
  eligible: boolean;
  status: AnalysisStatus;
  job: Job | null;
};
export type PeopleState = {
  map_ready: boolean;
  ai_available: boolean;
  ai_consent_at: string | null;
  min_text_messages: number;
  people: PersonSummary[];
};

export type ObservationCategory =
  | "communication_fingerprint"
  | "humour_mechanics"
  | "conversation_habits"
  | "topic_behaviour"
  | "argument_patterns"
  | "interaction_patterns"
  | "contradictions"
  | "signature_behaviours"
  | "group_contribution"
  | "temporal_changes";
export type Observation = {
  id: string;
  category: ObservationCategory;
  title: string;
  observation: string;
  explanation: string;
  context: string;
  frequency: "one_off" | "occasional" | "recurring" | "constant";
  message_ids: string[];
  evidence_strength: "strong" | "moderate" | "weak";
  confidence: "high" | "medium" | "low";
  alternative_interpretation: string;
  verdict: "VALID" | "WEAK_EVIDENCE";
  qa_reason: string;
};
export type Claim = { text: string; observation_ids: string[] };
export type PersonalityProfile = {
  archetype: string;
  signature_sentence: string;
  narrative: string[];
  narrative_observation_ids: string[];
  signature_traits: {
    name: string;
    explanation: string;
    observation_ids: string[];
  }[];
  humour_profile: Claim;
  group_role: Claim;
  contradictions: Claim[];
  changes_over_time: Claim | null;
};
export type CharacterMatch = {
  slot: "best" | "second" | "funniest" | "villain" | "contrast";
  character_id: string;
  fit: "uncanny" | "strong" | "partial" | "opposite";
  headline: string;
  similarities: Claim[];
  differences: Claim[];
  character: {
    id: string;
    name: string;
    work: string;
    medium: string;
    villain: boolean;
    traits: string[];
  };
};
export type RoastItem = {
  id: string;
  category: string;
  text: string;
  observation_ids: string[];
};
export type ProfileState = {
  participant_id: string;
  display_name: string;
  eligible: boolean;
  unavailable_reason: string | null;
  status: AnalysisStatus;
  job: Job | null;
  config: AnalysisConfig;
  measured: ParticipantStats | null;
  observations: Observation[] | null;
  observations_dropped: Record<string, number>;
  frequency_adjustments: number;
  profile: PersonalityProfile | null;
  matches: CharacterMatch[] | null;
  roasts: {
    items: RoastItem[];
    variant: number;
    dropped: Record<string, number>;
  } | null;
  evidence: Record<string, EvidenceMessage>;
};

const chatPath = (chatId: string) => `/chats/${encodeURIComponent(chatId)}`;

export const getPeople = (chatId: string) =>
  apiGet<PeopleState>(`${chatPath(chatId)}/people`);

export type GroupClaim = {
  title: string; text: string; message_ids: string[]; participant_ids: string[];
  qa_verdict: "VALID" | "WEAK_EVIDENCE" | "UNSUPPORTED" | "CONTRADICTED" | "DUPLICATE" | "INAPPROPRIATE" | null;
  qa_reason: string | null;
};
export type GroupData = {
  archetype: string; overview: GroupClaim; dynamics: GroupClaim[]; collective_humour: GroupClaim[];
  roles: GroupClaim[]; awards: GroupClaim[]; uncertainties: string[];
};
export type GroupState = {
  status: AnalysisStatus; ai_available: boolean; map_ready: boolean; job: Job | null;
  result: null | { artifact_id: string; created_at: string; data: GroupData;
    reply_stats: { replier: string; replied_to: string; count: number }[];
    evidence: Record<string, EvidenceMessage> };
};
export type PairState = { status: AnalysisStatus; job: Job | null; result: null | {
  artifact_id: string; created_at: string; participants: string[]; data: {
    dynamic: GroupClaim; similarities: GroupClaim[]; differences: GroupClaim[]; collaboration: GroupClaim;
  }; evidence: Record<string, EvidenceMessage>;
}; };
export const getGroup = (chatId: string) => apiGet<GroupState>(`${chatPath(chatId)}/group`);
export const startGroup = (chatId: string) => apiPost<GroupState>(`${chatPath(chatId)}/group`, {});
export const getPair = (chatId: string, a: string, b: string) =>
  apiGet<PairState>(`${chatPath(chatId)}/pairs?${new URLSearchParams({ participant_a: a, participant_b: b })}`);
export const startPair = (chatId: string, a: string, b: string) =>
  apiPost<PairState>(`${chatPath(chatId)}/pairs`, { participant_a: a, participant_b: b });

export type UniverseKind = "anime" | "superhero" | "sitcom" | "fantasy_kingdom" | "horror_movie" | "school_drama" | "custom";
export type UniverseTone = "comedy" | "drama" | "dark_comedy" | "epic" | "balanced";
export type UniverseConfig = { kind: UniverseKind; tone: UniverseTone; custom_name: string };
export type UniverseClaim = {
  qa_verdict: "VALID" | "WEAK_EVIDENCE" | null; qa_reason: string | null; message_ids: string[];
};
export type UniverseState = {
  status: AnalysisStatus; config: UniverseConfig; ai_available: boolean; map_ready: boolean;
  group_ready: boolean; job: Job | null;
  result: null | { artifact_id: string; created_at: string; config: UniverseConfig; evidence: Record<string, EvidenceMessage>;
    data: {
      series_title: string; tagline: string; genre: string; group_identity: string;
      cast: ({ participant_id: string; role: string; archetype: string; superpower: string;
        fictional_weakness: string; backstory: string; character_arc: string; signature_move: string; catchphrase: string;
        explanation: string } & UniverseClaim)[];
      setting: string; main_conflict: string; season_arc: string;
      episodes: {
        title: string; logline: string; story: string[]; spotlight: string[];
        key_scene: string; cliffhanger: string;
      }[]; finale: string; post_credit_scene: string;
      compatibility: ({ kind: string; title: string; participant_ids: string[]; explanation: string } & UniverseClaim)[];
    };
  };
};
const universePath = (chatId: string, config: UniverseConfig) =>
  `${chatPath(chatId)}/universe?${new URLSearchParams({ kind: config.kind, tone: config.tone, custom_name: config.custom_name })}`;
export const getUniverse = (chatId: string, config: UniverseConfig) =>
  apiGet<UniverseState>(universePath(chatId, config));
export const startUniverse = (chatId: string, config: UniverseConfig) =>
  apiPost<UniverseState>(`${chatPath(chatId)}/universe`, { config });

export type VisualSubject = "poster" | string;
export type VisualState = {
  status: "not_started" | "queued" | "running" | "failed" | "ready" | "unavailable";
  config: UniverseConfig; subject: string; ai_available: boolean; job: Job | null;
  asset: null | { id: string; subject: string; mime_type: string; url: string;
    visual_spec: { style_direction: string; character_design: string; composition: string };
    created_at: string };
  visual_spec: null | { style_direction: string; character_design: string; composition: string };
};
const visualQuery = (config: UniverseConfig, subject: string) => new URLSearchParams({
  kind: config.kind, tone: config.tone, custom_name: config.custom_name, subject,
}).toString();
export const getVisual = (chatId: string, config: UniverseConfig, subject: string) =>
  apiGet<VisualState>(`${chatPath(chatId)}/visuals?${visualQuery(config, subject)}`);
export const startVisual = (chatId: string, config: UniverseConfig, subject: string) =>
  apiPost<VisualState>(`${chatPath(chatId)}/visuals`, { config, subject });

export type WrappedState = {
  status: AnalysisStatus; year: number; participant_id: string | null; job: Job | null;
  artifact_id: string | null; created_at: string | null; facts: Record<string, unknown> | null;
  narrative: { headline: string; year_summary: string; highlight: string } | null;
};
export const getWrapped = (chatId: string, year: number, participantId?: string) => {
  const query = new URLSearchParams({ year: String(year) });
  if (participantId) query.set("participant_id", participantId);
  return apiGet<WrappedState>(`${chatPath(chatId)}/wrapped?${query}`);
};
export const startWrapped = (chatId: string, year: number, participantId?: string, regenerate = false) =>
  apiPost<WrappedState>(`${chatPath(chatId)}/wrapped`, { year, participant_id: participantId ?? null, regenerate });
export type LoreState = {
  status: "map_required" | "ready"; overview: string | null;
  topics: { label: string; description: string; message_ids: string[] }[];
  running_jokes: { title: string; description: string; origin_message_id: string; message_ids: string[] }[];
  references: { name: string; description: string; message_ids: string[] }[];
  nicknames: { nickname: string; participant_id: string | null; description: string; message_ids: string[] }[];
  traditions: { title: string; description: string; message_ids: string[] }[];
  interaction_patterns: { description: string; participant_ids: string[]; message_ids: string[] }[];
  incidents: { title: string; description: string; message_ids: string[] }[];
  periods: { label: string; description: string; start_message_id: string; end_message_id: string }[];
  evidence: Record<string, EvidenceMessage>;
};
export const getLore = (chatId: string) => apiGet<LoreState>(`${chatPath(chatId)}/lore`);

export type AskStatus = { ai_available: boolean; ai_consent_at: string | null };
export type AskResult = {
  answer: string; not_found: boolean; citations: string[];
  evidence: Record<string, EvidenceMessage>;
};
export const getAskStatus = (chatId: string) => apiGet<AskStatus>(`${chatPath(chatId)}/ask`);
export const askChat = (chatId: string, input: {
  question: string; participant_id?: string; consent?: boolean;
}) => apiPost<AskResult>(`${chatPath(chatId)}/ask`, input);
export const getProfile = (
  chatId: string,
  participantId: string,
  roast: RoastLevel,
) =>
  apiGet<ProfileState>(
    `${chatPath(chatId)}/people/${encodeURIComponent(participantId)}?roast=${encodeURIComponent(roast)}`,
  );
export const startProfile = (
  chatId: string,
  participantId: string,
  roast: RoastLevel,
) =>
  apiPost<ProfileState>(
    `${chatPath(chatId)}/people/${encodeURIComponent(participantId)}/profile`,
    {
      config: { roast },
    },
  );
export const regenerateRoasts = (
  chatId: string,
  participantId: string,
  roast: RoastLevel,
) =>
  apiPost<ProfileState>(
    `${chatPath(chatId)}/people/${encodeURIComponent(participantId)}/roasts`,
    {
      config: { roast },
    },
  );
