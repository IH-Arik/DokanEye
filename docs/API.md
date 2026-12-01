# DokanEye API contract (v0.1)

Three parts, one repo:

```
ai/  ──(POST /api/internal/events, service token)──►  backend/  ──(REST + WebSocket, cookie)──►  frontend/
ai/  ──(MJPEG on 127.0.0.1:8100)──►  backend/ /api/stream (login checked)  ──►  frontend/
```

- The **frontend** only talks to the **backend** (`/api/...`). It never reaches the AI service directly.
- The **AI service** only talks to the **backend** (events, status) and exposes its video stream on localhost.
- All times are ISO 8601 with timezone. All bodies are JSON unless noted.

## Auth (owner)

Session in an `HttpOnly`, `SameSite=Lax` cookie. Every non-GET request sends header `X-CSRF-Token` equal to the `csrf_token` cookie (double submit).

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/auth/login` | `{username, password}` | `200 {username, role}` · `401 {detail, tries_left}` · `429 {detail, retry_after_s}` |
| POST | `/api/auth/logout` | — | `204` |
| GET | `/api/auth/me` | — | `200 {username, role}` · `401` |

## Events

```ts
type EventType = "theft" | "normal";
type EventStatus = "new" | "ok" | "checking" | "confirmed" | "false_alarm";
interface DokanEvent {
  id: string;            // 24-hex
  ts: string;            // ISO time
  camera: string;        // "Cam 1"
  shelf: string;         // "Shelf B"
  type: EventType;
  status: EventStatus;   // normal events are "ok"
  confidence: number;    // 0..1
  level: "low" | "medium" | "high";
  wrist: "left" | "right";
  where: string;         // "near hip (pocket)" | "basket zone"
  note: string | null;   // e.g. product, for demo data
  snapshot_url: string | null;   // "/api/snapshots/<id>.jpg" for theft
  reviewed_by: string | null;
  reviewed_at: string | null;
}
```

| Method | Path | Query / body | Response |
|---|---|---|---|
| GET | `/api/events` | `filter=all\|theft\|normal\|false_alarm`, `limit` (≤ 500) | `{items: DokanEvent[], counts: {all, theft, normal, false_alarm}}` |
| GET | `/api/events/{id}` | — | `DokanEvent` · `404` |
| POST | `/api/events/{id}/review` | `{status: "checking" \| "confirmed" \| "false_alarm"}` | `DokanEvent` · `400` · `404` |
| GET | `/api/stats/today` | — | `{normal, theft, false_alarm}` |
| GET | `/api/snapshots/{id}.jpg` | — | `image/jpeg` (login required) |

## Live

| Method | Path | Response |
|---|---|---|
| GET | `/api/status` | `LiveStatus` |
| WS | `/api/ws` | messages `{type: "status", data: LiveStatus}` and `{type: "event", data: DokanEvent}` |
| GET | `/api/stream` | `multipart/x-mixed-replace` MJPEG with the AI overlay |
| POST | `/api/source/video` | body = the video file (≤ 300 MB, `.mp4/.avi/.mov/.mkv/.webm`), header `X-Filename`, CSRF → `200 {video}` · `400` unreadable · `413` too big · `503` AI offline. The AI plays it (looping) instead of the camera |
| DELETE | `/api/source/video` | CSRF → `200 {video: null}`: back to the camera |

```ts
interface LiveStatus {
  state: "starting" | "watching" | "theft" | "normal" | "camera_offline" | "ai_offline";
  message: string;
  event_id: string | null;
  at: string | null;     // ISO time of the last decision
  fps: number;
  people: number;
  camera: string;        // "Cam 1"
  shelf: string;         // "Shelf B"
  source: "camera" | "video";  // "video" while an uploaded test video plays
  video: string | null;  // its file name
}
```

## Internal (AI → backend)

Header `Authorization: Bearer <AI_SERVICE_TOKEN>` (shared secret from `.env`). Not reachable from the browser.

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/internal/events` | event fields (no `id`) + `snapshot_b64` (JPEG, theft only) | `201 {id}` |
| POST | `/api/internal/status` | `LiveStatus` | `204` |

The AI service's own server (`127.0.0.1:8100`, backend only) also takes `POST /source` (video body, `X-Filename`) and `DELETE /source` with the same Bearer token.

## Health

`GET /api/healthz` → `200 {ok, mongo, ai}` or `503`.
