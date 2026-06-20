/**
 * API service — talks to FastAPI backend (auth + data).
 */

const API_BASE = "http://localhost:8000";

// ── Token helpers ─────────────────────────────────────────────
export function getToken(): string | null {
  return localStorage.getItem("access_token");
}

export function setToken(token: string) {
  localStorage.setItem("access_token", token);
}

export function clearToken() {
  localStorage.removeItem("access_token");
}

// ── Types ─────────────────────────────────────────────────────
export interface UserOut {
  id: number;
  full_name: string;
  email: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserOut;
}

export interface ProjectOut {
  id: string;
  user_id: number;
  name: string;
  kb: number;
  created_at: string;
}

export interface ConversationOut {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface GlobalConversationOut {
  id: string;
  user_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface MessageOut {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

// ── Generic request helper ────────────────────────────────────
async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

// ── Auth API ──────────────────────────────────────────────────
export const authApi = {
  signUp(full_name: string, email: string, password: string) {
    return request<AuthResponse>("/auth/signup", {
      method: "POST",
      body: JSON.stringify({ full_name, email, password }),
    });
  },

  signIn(email: string, password: string) {
    return request<AuthResponse>("/auth/signin", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  getMe() {
    return request<UserOut>("/auth/me");
  },
};

// ── Data API ──────────────────────────────────────────────────
export const dataApi = {
  // Projects
  getProjects() {
    return request<ProjectOut[]>("/data/projects");
  },
  checkProjectName(name: string) {
    return request<{ exists: boolean }>(
      `/data/projects/check-name?name=${encodeURIComponent(name)}`
    );
  },
  createProject(name: string) {
    return request<ProjectOut>("/data/projects", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  updateProject(projectId: string, name: string) {
    return request<ProjectOut>(`/data/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
  },
  deleteProject(projectId: string) {
    return request<{ detail: string }>(`/data/projects/${projectId}`, {
      method: "DELETE",
    });
  },
  incrementKB(projectId: string) {
    return request<ProjectOut>(`/data/projects/${projectId}/increment-kb`, {
      method: "PATCH",
    });
  },

  // Conversations
  getConversations(projectId: string) {
    return request<ConversationOut[]>(
      `/data/projects/${projectId}/conversations`
    );
  },
  createConversation(projectId: string, title: string = "New Chat") {
    return request<ConversationOut>(
      `/data/projects/${projectId}/conversations`,
      { method: "POST", body: JSON.stringify({ title }) }
    );
  },
  updateConversation(conversationId: string, title: string) {
    return request<ConversationOut>(`/data/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    });
  },
  deleteConversation(conversationId: string) {
    return request<{ detail: string }>(`/data/conversations/${conversationId}`, {
      method: "DELETE",
    });
  },

  // Messages
  getMessages(conversationId: string) {
    return request<MessageOut[]>(
      `/data/conversations/${conversationId}/messages`
    );
  },
  createMessage(
    conversationId: string,
    role: "user" | "assistant",
    content: string
  ) {
    return request<MessageOut>(
      `/data/conversations/${conversationId}/messages`,
      { method: "POST", body: JSON.stringify({ role, content }) }
    );
  },

  // Global Conversations
  getGlobalConversations() {
    return request<GlobalConversationOut[]>("/data/global-conversations");
  },
  createGlobalConversation(title: string = "New Chat") {
    return request<GlobalConversationOut>("/data/global-conversations", {
      method: "POST",
      body: JSON.stringify({ title }),
    });
  },
  getGlobalMessages(conversationId: string) {
    return request<MessageOut[]>(
      `/data/global-conversations/${conversationId}/messages`
    );
  },
  createGlobalMessage(
    conversationId: string,
    role: "user" | "assistant",
    content: string
  ) {
    return request<MessageOut>(
      `/data/global-conversations/${conversationId}/messages`,
      { method: "POST", body: JSON.stringify({ role, content }) }
    );
  },
  updateGlobalConversation(conversationId: string, title: string) {
    return request<GlobalConversationOut>(
      `/data/global-conversations/${conversationId}`,
      { method: "PATCH", body: JSON.stringify({ title }) }
    );
  },
  deleteGlobalConversation(conversationId: string) {
    return request<{ detail: string }>(`/data/global-conversations/${conversationId}`, {
      method: "DELETE",
    });
  },
};

// ── Chat API ──────────────────────────────────────────────────
export interface ChatAttachment {
  type: "link" | "pdf";
  url?: string;
  file_id?: string;
  filename?: string;
}

export interface ChatCompletionRequest {
  model_id: string;
  message: string;
  conversation_id?: string;
  project_id?: string;
  attachments?: ChatAttachment[];
  // Legacy fields
  system_prompt?: string;
  history?: { role: "user" | "assistant"; content: string }[];
}

export interface ChatCompletionResponse {
  reply: string;
  model_id: string;
}

export interface FileUploadResponse {
  file_id: string;
  filename: string;
}

export const chatApi = {
  /** Upload a PDF file for chat attachment */
  async upload(file: File): Promise<FileUploadResponse> {
    const token = getToken();
    const formData = new FormData();
    formData.append("file", file);

    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}/chat/upload`, {
      method: "POST",
      headers,
      body: formData,
    });

    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `Upload failed (${res.status})`);
    }
    return res.json();
  },

  /** Non-streaming completion */
  complete(body: ChatCompletionRequest) {
    return request<ChatCompletionResponse>("/chat/completions", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  /** Streaming completion – returns a ReadableStream of SSE frames */
  async completeStream(
    body: ChatCompletionRequest,
    onToken: (token: string) => void,
    onDone: () => void,
    onError?: (err: string) => void,
  ): Promise<void> {
    const token = getToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}/chat/completions/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
    });

    if (!res.ok || !res.body) {
      onError?.(`Stream request failed (${res.status})`);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6).trim();
        if (payload === "[DONE]") {
          onDone();
          return;
        }
        try {
          const data = JSON.parse(payload);
          if (data.error) {
            onError?.(data.error);
            return;
          }
          if (data.token) onToken(data.token);
        } catch {
          // skip malformed frames
        }
      }
    }
    onDone();
  },

  /** List available models */
  listModels() {
    return request<{ id: string; label: string; provider: string }[]>(
      "/chat/models"
    );
  },
};

// ── Pipeline types ────────────────────────────────────────────
export interface PipelineStartResponse {
  session_id: string;
  status: string;
}

export interface InterruptData {
  type: string;
  message: string;
  options?: string[];
  sources?: Array<{ url: string; domain: string; type: string; status: string }>;
  domains_by_subject?: Record<string, string[]>;
  sub_subjects_by_category?: Record<string, string[]>;
  multi_select: boolean;
}

export interface CompletionReport {
  session_id: string;
  subject: string;
  sub_subjects_selected: string[];
  domains_searched: string[];
  statistics: Record<string, number>;
  errors: Array<{ url: string; stage: string; error: string }>;
  completed_at: string;
}

export interface PipelineStatusResponse {
  session_id: string;
  pipeline_status: string;
  interrupt?: InterruptData | null;
  current_node?: string | null;
  stats: Record<string, unknown>;
  completion_report?: CompletionReport | null;
  error?: string | null;
}

export interface SSEEvent {
  type: "status" | "log" | "interrupt" | "complete" | "error";
  step?: string;
  status?: string;
  message?: string;
  node_name?: string;
  interrupt?: InterruptData;
  completion_report?: CompletionReport;
}

// ── Pipeline API ──────────────────────────────────────────────
export const pipelineApi = {
  start(subject: string, projectId: string = "") {
    return request<PipelineStartResponse>("/pipeline/start", {
      method: "POST",
      body: JSON.stringify({ subject, project_id: projectId }),
    });
  },

  getStatus(sessionId: string) {
    return request<PipelineStatusResponse>(`/pipeline/${sessionId}/status`);
  },

  resume(sessionId: string, selection: unknown[]) {
    return request<{ status: string }>(`/pipeline/${sessionId}/resume`, {
      method: "POST",
      body: JSON.stringify({ selection }),
    });
  },

  /**
   * Connect to SSE stream for real-time pipeline status updates.
   * Returns an abort function to disconnect.
   */
  connectSSE(
    sessionId: string,
    onEvent: (event: SSEEvent) => void,
    onError?: (err: Error) => void
  ): () => void {
    const controller = new AbortController();

    (async () => {
      try {
        const res = await fetch(
          `${API_BASE}/pipeline/${sessionId}/events`,
          { signal: controller.signal }
        );
        if (!res.ok || !res.body) {
          onError?.(new Error(`SSE connection failed (${res.status})`));
          return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          let currentEventType = "message";
          for (const line of lines) {
            if (line.startsWith("event: ")) {
              currentEventType = line.slice(7).trim();
            } else if (line.startsWith("data: ")) {
              try {
                const data = JSON.parse(line.slice(6));
                onEvent({ type: currentEventType as SSEEvent["type"], ...data });
              } catch {
                // skip malformed data
              }
              currentEventType = "message";
            }
            // skip heartbeat comments (lines starting with ":")
          }
        }
      } catch (err: unknown) {
        if (err instanceof Error && err.name !== "AbortError") {
          onError?.(err);
        }
      }
    })();

    return () => controller.abort();
  },
};

