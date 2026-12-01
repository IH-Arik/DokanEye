import {
  ApiError,
  type Api,
  type DokanEvent,
  type EventFilter,
  type EventList,
  type LiveStatus,
  type ReviewStatus,
  type TodayStats,
  type User,
} from "./types";

function csrfToken(): string {
  const m = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken();
  const res = await fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, (data as { detail?: string }).detail ?? res.statusText, data);
  return data as T;
}

async function sendVideo(method: "POST" | "DELETE", file?: File): Promise<{ video: string }> {
  const headers: Record<string, string> = { Accept: "application/json", "X-CSRF-Token": csrfToken() };
  // header values must be plain ASCII; the name is only shown back to the owner
  if (file) headers["X-Filename"] = file.name.replace(/[^ -~]/g, "_");
  const res = await fetch("/api/source/video", { method, headers, credentials: "same-origin", body: file });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, (data as { detail?: string }).detail ?? res.statusText, data);
  return data as { video: string };
}

const POLL_MS = 1000;

export const httpApi: Api = {
  mode: "real",
  login: (username, password) => request<User>("POST", "/api/auth/login", { username, password }),
  logout: () => request<void>("POST", "/api/auth/logout"),
  async me() {
    try {
      return await request<User>("GET", "/api/auth/me");
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return null;
      throw e;
    }
  },
  events: (filter: EventFilter, limit = 200) =>
    request<EventList>("GET", `/api/events?filter=${encodeURIComponent(filter)}&limit=${limit}`),
  event: (id: string) => request<DokanEvent>("GET", `/api/events/${encodeURIComponent(id)}`),
  review: (id: string, status: ReviewStatus) =>
    request<DokanEvent>("POST", `/api/events/${encodeURIComponent(id)}/review`, { status }),
  today: () => request<TodayStats>("GET", "/api/stats/today"),
  status: () => request<LiveStatus>("GET", "/api/status"),
  streamUrl: () => "/api/stream",
  playVideo: (file: File) => sendVideo("POST", file),
  stopVideo: async () => {
    await sendVideo("DELETE");
  },
  subscribe(onStatus, onEvent) {
    // WebSocket first; if it drops, poll /api/status until it reconnects.
    let ws: WebSocket | null = null;
    let poll: number | undefined;
    let retry: number | undefined;
    let closed = false;
    const startPolling = () => {
      if (poll) return;
      poll = window.setInterval(() => httpApi.status().then(onStatus).catch(() => {}), POLL_MS);
    };
    const connect = () => {
      if (closed) return;
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/api/ws`);
      ws.onopen = () => {
        window.clearInterval(poll);
        poll = undefined;
      };
      ws.onmessage = (msg) => {
        try {
          const m = JSON.parse(msg.data) as { type: string; data: unknown };
          if (m.type === "status") onStatus(m.data as LiveStatus);
          if (m.type === "event") onEvent(m.data as DokanEvent);
        } catch {
          // Ignore malformed frames instead of breaking the live stream.
        }
      };
      ws.onclose = (ev) => {
        if (closed || ev.code === 4401) return;
        startPolling();
        retry = window.setTimeout(connect, 3000);
      };
    };
    connect();
    return () => {
      closed = true;
      window.clearInterval(poll);
      window.clearTimeout(retry);
      ws?.close();
    };
  },
};
