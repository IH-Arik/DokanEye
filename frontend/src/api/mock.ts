// In-browser fake backend so the UI runs before the real backend exists (VITE_API_MODE=mock).

import {
  ApiError,
  type Api,
  type DokanEvent,
  type EventFilter,
  type EventType,
  type LiveStatus,
  type User,
} from "./types";

export const MOCK_LOGIN = { username: "owner", password: "demo-password" };

const SNAPSHOT = "/demo/shop-cam1.jpg";
const CAMERA = "Cam 1";
const SHELF = "Shelf B";

// minutes ago, type, status, confidence, wrist, note
const SEED: [number, EventType, DokanEvent["status"], number, "left" | "right", string][] = [
  [12, "theft", "new", 0.87, "right", "Water bottle"],
  [19, "normal", "ok", 0.94, "right", "Water bottle"],
  [47, "normal", "ok", 0.91, "left", "Toothpaste"],
  [63, "theft", "checking", 0.71, "left", "Soap bar"],
  [88, "normal", "ok", 0.89, "right", "Shampoo sachet"],
  [124, "theft", "confirmed", 0.81, "right", "Chips packet"],
  [151, "normal", "ok", 0.93, "right", "Noodles"],
  [176, "theft", "false_alarm", 0.48, "right", "Hand in pocket, no item"],
  [203, "normal", "ok", 0.88, "left", "Biscuits"],
  [245, "normal", "ok", 0.96, "right", "Juice"],
  [290, "theft", "confirmed", 0.84, "right", "Chocolate"],
  [331, "normal", "ok", 0.9, "right", "Milk powder"],
  [372, "normal", "ok", 0.55, "left", "Dim light"],
  [418, "theft", "false_alarm", 0.52, "left", "Took out a phone"],
  [466, "normal", "ok", 0.92, "right", "Soft drink"],
  [1380, "normal", "ok", 0.9, "right", "Rice pack"],
  [1425, "theft", "confirmed", 0.79, "left", "Battery pack"],
  [1470, "normal", "ok", 0.87, "right", "Detergent"],
  [1512, "theft", "new", 0.66, "right", "Lipstick"],
  [1560, "normal", "ok", 0.93, "left", "Tea pack"],
];

const level = (c: number) => (c < 0.5 ? "low" : c < 0.75 ? "medium" : "high") as DokanEvent["level"];
const hexId = (n: number) => n.toString(16).padStart(24, "0");
let nextId = 1000;

function makeEvent(minutesAgo: number, type: EventType, status: DokanEvent["status"], conf: number,
  wrist: "left" | "right", note: string | null): DokanEvent {
  const reviewed = ["checking", "confirmed", "false_alarm"].includes(status);
  return {
    id: hexId(nextId++),
    ts: new Date(Date.now() - minutesAgo * 60_000).toISOString(),
    camera: CAMERA,
    shelf: SHELF,
    type,
    status,
    confidence: conf,
    level: level(conf),
    wrist,
    where: type === "theft" ? "near hip (pocket)" : "basket zone",
    note,
    snapshot_url: type === "theft" ? SNAPSHOT : null,
    reviewed_by: reviewed ? "owner" : null,
    reviewed_at: reviewed ? new Date().toISOString() : null,
  };
}

const events: DokanEvent[] = SEED.map((s) => makeEvent(...s));
const SESSION_KEY = "dokaneye-mock-user"; // keeps the demo login across page reloads
let user: User | null = (() => {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? "null") as User | null;
  } catch {
    return null;
  }
})();
function saveUser(u: User | null) {
  user = u;
  try {
    if (u) sessionStorage.setItem(SESSION_KEY, JSON.stringify(u));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    /* storage blocked: login lasts until reload */
  }
}
let status: LiveStatus = {
  state: "watching", message: "Watching", event_id: null, at: null, fps: 14.8, people: 1, camera: CAMERA, shelf: SHELF,
};
const statusListeners = new Set<(s: LiveStatus) => void>();
const eventListeners = new Set<(e: DokanEvent) => void>();
const delay = <T>(v: T) => new Promise<T>((r) => setTimeout(() => r(v), 120));

function requireUser() {
  if (!user) throw new ApiError(401, "Not signed in");
}

function matches(e: DokanEvent, f: EventFilter) {
  if (f === "all") return true;
  if (f === "false_alarm") return e.status === "false_alarm";
  return e.type === f;
}

function publish(s: LiveStatus) {
  status = s;
  statusListeners.forEach((l) => l(s));
}

/** Demo control on the live page: pretend the AI just decided. */
export function simulate(kind: EventType) {
  const e = makeEvent(0, kind, kind === "theft" ? "new" : "ok", kind === "theft" ? 0.87 : 0.94, "right", "Water bottle");
  events.unshift(e);
  eventListeners.forEach((l) => l(e));
  publish({
    ...status,
    state: kind,
    message: kind === "theft" ? "Product went into a pocket" : "Product placed in the basket",
    event_id: e.id,
    at: e.ts,
  });
}

export const mockApi: Api = {
  mode: "mock",
  async login(username, password) {
    if (username !== MOCK_LOGIN.username || password !== MOCK_LOGIN.password) {
      throw new ApiError(401, "Username or password is wrong.", { tries_left: 4 });
    }
    saveUser({ username, role: "owner" });
    return delay(user!);
  },
  async logout() {
    saveUser(null);
  },
  async me() {
    return delay(user);
  },
  async events(filter, limit = 200) {
    requireUser();
    const counts = { all: 0, theft: 0, normal: 0, false_alarm: 0 } as Record<EventFilter, number>;
    for (const f of Object.keys(counts) as EventFilter[]) counts[f] = events.filter((e) => matches(e, f)).length;
    return delay({ items: events.filter((e) => matches(e, filter)).slice(0, limit), counts });
  },
  async event(id) {
    requireUser();
    const e = events.find((x) => x.id === id);
    if (!e) throw new ApiError(404, "Event not found");
    return delay(e);
  },
  async review(id, newStatus) {
    requireUser();
    const e = events.find((x) => x.id === id);
    if (!e) throw new ApiError(404, "Event not found");
    Object.assign(e, { status: newStatus, reviewed_by: user!.username, reviewed_at: new Date().toISOString() });
    return delay({ ...e });
  },
  async today() {
    requireUser();
    const start = new Date();
    start.setHours(0, 0, 0, 0);
    const t = events.filter((e) => new Date(e.ts) >= start);
    return delay({
      normal: t.filter((e) => e.type === "normal").length,
      theft: t.filter((e) => e.type === "theft" && e.status !== "false_alarm").length,
      false_alarm: t.filter((e) => e.status === "false_alarm").length,
    });
  },
  async status() {
    requireUser();
    return delay(status);
  },
  streamUrl: () => SNAPSHOT,
  async playVideo(file: File) {
    requireUser();
    publish({ ...status, source: "video", video: file.name });
    return delay({ video: file.name });
  },
  async stopVideo() {
    requireUser();
    publish({ ...status, source: "camera", video: null });
    await delay(null);
  },
  subscribe(onStatus, onEvent) {
    statusListeners.add(onStatus);
    eventListeners.add(onEvent);
    onStatus(status);
    const jitter = window.setInterval(() => publish({ ...status, fps: +(14 + Math.random() * 2).toFixed(1) }), 2000);
    return () => {
      window.clearInterval(jitter);
      statusListeners.delete(onStatus);
      eventListeners.delete(onEvent);
    };
  },
};
