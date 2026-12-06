import type {
  AudienceLevel,
  ChatResponse,
  ServiceStatus,
  SuggestionsResponse,
  SyntheticCaseSummary,
} from "../types/chatbot";

const API_BASE =
  import.meta.env.VITE_NEURO_ASSISTANT_API_URL || "http://127.0.0.1:8001/api/v1";

export interface AuthHeadersOptions {
  token?: string | null;
  getToken?: () => Promise<string | null>;
  userId?: string | null;
  devUserId?: string | null;
}

export type ChatbotErrorKind =
  | "network_error"
  | "timeout"
  | "auth_error"
  | "forbidden"
  | "not_found"
  | "incomplete_report"
  | "rate_limit"
  | "server_error";

export class ChatbotApiError extends Error {
  status?: number;
  kind: ChatbotErrorKind;

  constructor(message: string, kind: ChatbotErrorKind, status?: number) {
    super(message);
    this.name = "ChatbotApiError";
    this.kind = kind;
    this.status = status;
  }
}

async function buildHeaders(auth?: AuthHeadersOptions): Promise<Record<string, string>> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  let bearer = auth?.token || null;
  if (!bearer && typeof auth?.getToken === "function") {
    try {
      bearer = await auth.getToken();
    } catch {
      bearer = null;
    }
  }
  if (bearer) {
    headers["Authorization"] = `Bearer ${bearer}`;
  } else if (auth?.devUserId) {
    headers["X-Dev-User-Id"] = auth.devUserId;
  }
  return headers;
}

async function parseErrorResponse(res: Response): Promise<ChatbotApiError> {
  let detail = "";
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") {
      detail = data.detail;
    } else if (data?.message) {
      detail = String(data.message);
    }
  } catch {
    detail = await res.text().catch(() => "");
  }

  if (res.status === 401) {
    return new ChatbotApiError(
      detail || "Authentication is required or your session has expired. Please sign in to continue.",
      "auth_error",
      401
    );
  }
  if (res.status === 403) {
    return new ChatbotApiError(
      detail || "You are not authorized to access this patient report.",
      "forbidden",
      403
    );
  }
  if (res.status === 404) {
    return new ChatbotApiError(
      detail || "No completed MRI report was found for the active case.",
      "not_found",
      404
    );
  }
  if (res.status === 409) {
    return new ChatbotApiError(
      detail || "MRI analysis is not yet completed for this case.",
      "incomplete_report",
      409
    );
  }
  if (res.status === 408 || res.status === 504) {
    return new ChatbotApiError(
      "The assistant request timed out. Please try again.",
      "timeout",
      res.status
    );
  }
  if (res.status === 429) {
    return new ChatbotApiError(
      detail || "Too many requests. Please wait a moment before asking again.",
      "rate_limit",
      429
    );
  }
  if (res.status === 503) {
    return new ChatbotApiError(
      detail || "Neuro AI Assistant service is temporarily unavailable.",
      "network_error",
      503
    );
  }
  return new ChatbotApiError(
    detail || `Assistant request failed with status ${res.status}.`,
    "server_error",
    res.status
  );
}

export async function fetchAssistantReadiness(): Promise<{
  status: ServiceStatus;
  localFallback: boolean;
}> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const res = await fetch(`${API_BASE}/ready`, {
      signal: controller.signal,
    });
    if (!res.ok) {
      return { status: "unavailable", localFallback: false };
    }
    const data = await res.json();
    const hasCloud = Boolean(
      data?.providers?.gemini_configured || data?.providers?.groq_configured
    );
    const hasLocal = Boolean(data?.providers?.local_fallback);
    if (hasCloud) {
      return { status: "online", localFallback: hasLocal };
    }
    if (hasLocal) {
      return { status: "limited", localFallback: true };
    }
    return { status: "unavailable", localFallback: false };
  } catch {
    return { status: "unavailable", localFallback: false };
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchSuggestions(
  caseId: string | null,
  auth?: AuthHeadersOptions
): Promise<SuggestionsResponse> {
  const qs = caseId ? `?case_id=${encodeURIComponent(caseId)}` : "";
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/suggestions${qs}`, {
      headers: await buildHeaders(auth),
    });
  } catch {
    throw new ChatbotApiError(
      "Unable to reach the Neuro AI Assistant backend. Please check your connection and try again.",
      "network_error"
    );
  }
  if (!res.ok) {
    throw await parseErrorResponse(res);
  }
  return res.json();
}

export async function fetchAccessibleCases(
  auth?: AuthHeadersOptions
): Promise<SyntheticCaseSummary[]> {
  const res = await fetch(`${API_BASE}/reports`, {
    headers: await buildHeaders(auth),
  });
  if (!res.ok) return [];
  const data = await res.json();
  return data.cases || [];
}

export async function fetchAuthorizedReport(
  caseId: string,
  auth?: AuthHeadersOptions
): Promise<Record<string, any> | null> {
  const res = await fetch(`${API_BASE}/reports/${encodeURIComponent(caseId)}`, {
    headers: await buildHeaders(auth),
  });
  if (!res.ok) return null;
  const data = await res.json();
  return data.report || null;
}

export async function resetChatSession(
  sessionId: string,
  caseId: string | null,
  auth?: AuthHeadersOptions
): Promise<void> {
  await fetch(`${API_BASE}/sessions/reset`, {
    method: "POST",
    headers: await buildHeaders(auth),
    body: JSON.stringify({ session_id: sessionId, case_id: caseId }),
  });
}

export async function signoutSessions(auth?: AuthHeadersOptions): Promise<void> {
  await fetch(`${API_BASE}/sessions/signout`, {
    method: "POST",
    headers: await buildHeaders(auth),
  });
}

export async function clearCaseContext(
  sessionId: string,
  auth?: AuthHeadersOptions
): Promise<void> {
  await fetch(`${API_BASE}/sessions/clear-case`, {
    method: "POST",
    headers: await buildHeaders(auth),
    body: JSON.stringify({ session_id: sessionId, case_id: "" }),
  });
}

export async function streamChatMessage(params: {
  sessionId: string | null;
  caseId: string | null;
  message: string;
  audienceLevel?: AudienceLevel;
  preferredLanguage?: string;
  auth?: AuthHeadersOptions;
  signal?: AbortSignal;
  onMeta?: (meta: {
    session_id: string;
    mode: "brain_knowledge" | "patient_report";
    provider: string;
    fallback_active: boolean;
  }) => void;
  onToken?: (text: string) => void;
  onDone?: (finalResponse: ChatResponse) => void;
}): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers: await buildHeaders(params.auth),
      signal: params.signal,
      body: JSON.stringify({
        session_id: params.sessionId,
        case_id: params.caseId,
        message: params.message,
        audience_level: params.audienceLevel || "auto",
        preferred_language: params.preferredLanguage,
      }),
    });
  } catch (err: any) {
    if (err?.name === "AbortError") throw err;
    throw new ChatbotApiError(
      "Unable to reach the Neuro AI Assistant backend. Please check your connection and try again.",
      "network_error"
    );
  }

  if (!res.ok || !res.body) {
    throw await parseErrorResponse(res);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "message";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const raw = line.slice(5).trim();
        if (!raw) continue;
        try {
          const parsed = JSON.parse(raw);
          if (currentEvent === "meta" && params.onMeta) {
            params.onMeta(parsed);
          } else if (currentEvent === "token" && params.onToken) {
            params.onToken(parsed.text || "");
          } else if (currentEvent === "done" && params.onDone) {
            params.onDone(parsed as ChatResponse);
          }
        } catch {
          // Ignore malformed keepalive lines
        }
      }
    }
  }
}
