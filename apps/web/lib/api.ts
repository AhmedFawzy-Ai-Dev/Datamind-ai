import { clearTokens, getAccessToken, getRefreshToken, setTokens } from "@/lib/auth";
import type {
  AuthResponse,
  ChatResponse,
  DatasetDetail,
  DatasetSummary,
  Message,
  Session,
  Workspace,
} from "@/lib/types";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// Dedupe concurrent refreshes: all 401s in flight share one refresh call.
let refreshInFlight: Promise<string | null> | null = null;

/** Exchange the stored refresh token for a new access token. Returns the new
 *  access token, or null if there is none / it failed (caller then clears). */
async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  const refresh = getRefreshToken();
  if (!refresh) return null;
  refreshInFlight = (async () => {
    try {
      const res = await fetch(`${API_URL}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) return null;
      const data = (await res.json()) as { access_token: string; refresh_token?: string | null };
      setTokens(data.access_token, data.refresh_token ?? refresh);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

async function request<T>(
  path: string,
  { method = "GET", body, auth = true, isForm = false }: {
    method?: string;
    body?: unknown;
    auth?: boolean;
    isForm?: boolean;
  } = {}
): Promise<T> {
  const send = (token: string | null) => {
    const headers: Record<string, string> = {};
    if (!isForm) headers["Content-Type"] = "application/json";
    if (token) headers["Authorization"] = `Bearer ${token}`;
    return fetch(`${API_URL}/api/v1${path}`, {
      method,
      headers,
      body: isForm ? (body as FormData) : body ? JSON.stringify(body) : undefined,
    });
  };

  let res = await send(auth ? getAccessToken() : null);
  // Access token likely expired: refresh once and retry before giving up.
  if (res.status === 401 && auth) {
    const fresh = await refreshAccessToken();
    if (fresh) res = await send(fresh);
    else clearTokens();
  }
  if (res.status === 401 && auth) clearTokens();
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : "Request failed");
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  register: (email: string, password: string, full_name: string) =>
    request<AuthResponse>("/auth/register", {
      method: "POST",
      body: { email, password, full_name },
      auth: false,
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: { email, password }, auth: false }),

  listWorkspaces: () => request<Workspace[]>("/workspaces"),
  createWorkspace: (name: string) =>
    request<Workspace>("/workspaces", { method: "POST", body: { name } }),
  getWorkspace: (id: string) => request<Workspace>(`/workspaces/${id}`),

  listDatasets: (ws: string) => request<DatasetSummary[]>(`/workspaces/${ws}/datasets`),
  getDataset: (ws: string, id: string) =>
    request<DatasetDetail>(`/workspaces/${ws}/datasets/${id}`),
  uploadDataset: (ws: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DatasetDetail>(`/workspaces/${ws}/datasets`, {
      method: "POST",
      body: form,
      isForm: true,
    });
  },

  listSessions: (ws: string) => request<Session[]>(`/workspaces/${ws}/sessions`),
  createSession: (ws: string, title: string, dataset_id: string | null) =>
    request<Session>(`/workspaces/${ws}/sessions`, {
      method: "POST",
      body: { title, dataset_id },
    }),
  listMessages: (ws: string, sid: string) =>
    request<Message[]>(`/workspaces/${ws}/sessions/${sid}/messages`),

  chat: (ws: string, sid: string, question: string) =>
    request<ChatResponse>(`/workspaces/${ws}/sessions/${sid}/chat`, {
      method: "POST",
      body: { question },
    }),
};

export interface SSEEvent {
  event: string;
  data: Record<string, unknown>;
}

/** Stream chat progress via POST + fetch ReadableStream (EventSource can't POST). */
export async function streamChat(
  ws: string,
  sid: string,
  question: string,
  onEvent: (e: SSEEvent) => void
): Promise<void> {
  const url = `${API_URL}/api/v1/workspaces/${ws}/sessions/${sid}/chat/stream`;
  const send = (token: string | null) =>
    fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ question }),
    });

  let res = await send(getAccessToken());
  // Access token likely expired: refresh once and retry before failing.
  if (res.status === 401) {
    const fresh = await refreshAccessToken();
    if (fresh) res = await send(fresh);
    else clearTokens();
  }
  if (res.status === 401) clearTokens();
  if (!res.ok || !res.body) throw new ApiError(res.status, "Failed to start stream");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";
    for (const chunk of chunks) {
      let event = "message";
      let data = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (data) {
        try {
          onEvent({ event, data: JSON.parse(data) });
        } catch {
          /* ignore malformed frame */
        }
      }
    }
  }
}
