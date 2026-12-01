// Mirrors docs/API.md — keep both in sync.

export type EventType = "theft" | "normal";
export type EventStatus = "new" | "ok" | "checking" | "confirmed" | "false_alarm";
export type ReviewStatus = "checking" | "confirmed" | "false_alarm";
export type EventFilter = "all" | "theft" | "normal" | "false_alarm";

export interface DokanEvent {
  id: string;
  ts: string;
  camera: string;
  shelf: string;
  type: EventType;
  status: EventStatus;
  confidence: number;
  level: "low" | "medium" | "high";
  wrist: "left" | "right";
  where: string;
  note: string | null;
  snapshot_url: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface EventList {
  items: DokanEvent[];
  counts: Record<EventFilter, number>;
}

export interface TodayStats {
  normal: number;
  theft: number;
  false_alarm: number;
}

export type LiveState = "starting" | "watching" | "theft" | "normal" | "camera_offline" | "ai_offline";

export interface LiveStatus {
  state: LiveState;
  message: string;
  event_id: string | null;
  at: string | null;
  fps: number;
  people: number;
  camera: string;
  shelf: string;
  /** "video" while an uploaded test video plays instead of the camera. */
  source?: "camera" | "video";
  video?: string | null;
}

export interface User {
  username: string;
  role: string;
}

export class ApiError extends Error {
  status: number;
  body: Record<string, unknown>;

  constructor(status: number, message: string, body: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

export interface Api {
  mode: "mock" | "real";
  login(username: string, password: string): Promise<User>;
  logout(): Promise<void>;
  me(): Promise<User | null>;
  events(filter: EventFilter, limit?: number): Promise<EventList>;
  event(id: string): Promise<DokanEvent>;
  review(id: string, status: ReviewStatus): Promise<DokanEvent>;
  today(): Promise<TodayStats>;
  status(): Promise<LiveStatus>;
  streamUrl(): string;
  /** Play a video file instead of the camera (for testing and demos). */
  playVideo(file: File): Promise<{ video: string }>;
  /** Go back to the live camera. */
  stopVideo(): Promise<void>;
  /** Subscribe to live updates; returns an unsubscribe function. */
  subscribe(onStatus: (s: LiveStatus) => void, onEvent: (e: DokanEvent) => void): () => void;
}
