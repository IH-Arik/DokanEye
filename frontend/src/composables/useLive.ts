import { computed, onMounted, onUnmounted, ref } from "vue";
import { api, type DokanEvent, type LiveStatus } from "../api";

// One shared connection for every component that wants live data (header, live page, …).
const status = ref<LiveStatus | null>(null);
const eventListeners = new Set<(e: DokanEvent) => void>();
let users = 0;
let stop = () => {};

function acquire() {
  if (users++ === 0) {
    stop = api.subscribe(
      (s) => (status.value = s),
      (e) => eventListeners.forEach((l) => l(e)),
    );
  }
}

function release() {
  if (--users === 0) stop();
}

/** Live status + newest events (WebSocket, or the mock in demo mode). */
export function useLive(onEvent?: (e: DokanEvent) => void) {
  onMounted(() => {
    acquire();
    if (onEvent) eventListeners.add(onEvent);
  });
  onUnmounted(() => {
    if (onEvent) eventListeners.delete(onEvent);
    release();
  });
  const offline = computed(() => status.value?.state === "camera_offline" || status.value?.state === "ai_offline");
  const cameraLabel = computed(() => {
    const s = status.value;
    if (!s) return "Connecting…";
    return offline.value ? `${s.camera} · Offline` : `${s.camera} · Live · ${Math.round(s.fps)} FPS`;
  });
  return { status, offline, cameraLabel };
}
