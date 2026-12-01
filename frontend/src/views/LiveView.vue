<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { api, type DokanEvent, type TodayStats } from "../api";
import { simulate } from "../api/mock";
import AppHeader from "../components/AppHeader.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { shortTime, time } from "../composables/format";
import { useAlertSound } from "../composables/useAlertSound";
import { useLive } from "../composables/useLive";

const today = ref<TodayStats>({ normal: 0, theft: 0, false_alarm: 0 });
const recent = ref<DokanEvent[]>([]);
const acked = ref<string | null>(null);
const busy = ref(false);
const error = ref("");
const streamError = ref(false);
const streamKey = ref(0);
const videoBusy = ref(false);
const videoInput = ref<HTMLInputElement | null>(null);
const isMock = api.mode === "mock";
const { muted, toggleMute, playAlertBeep } = useAlertSound();

async function refresh() {
  try {
    [today.value, recent.value] = await Promise.all([
      api.today(),
      api.events("theft", 3).then((r) => r.items),
    ]);
    error.value = "";
  } catch {
    error.value = "Could not load latest stats. Check your connection.";
  }
}

const { status } = useLive((ev) => {
  if (ev.type === "theft" && ev.status === "new") playAlertBeep();
  refresh();
});
onMounted(refresh);

const state = computed(() => status.value?.state ?? "starting");
const streamSrc = computed(() => {
  const base = api.streamUrl();
  if (isMock || !streamKey.value) return base;
  return `${base}${base.includes("?") ? "&" : "?"}t=${streamKey.value}`;
});
const meta = computed(() => {
  const s = status.value;
  return s ? `${s.camera} · ${s.shelf}${s.at ? " · " + time(s.at) : ""}` : "";
});
const lastPath = computed(() =>
  state.value === "theft" ? "shelf → pocket" : state.value === "normal" ? "shelf → basket" : "—",
);

function retryStream() {
  streamError.value = false;
  streamKey.value += 1;
}

const playingVideo = computed(() => status.value?.source === "video");

async function playVideo(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = ""; // picking the same file again should work too
  if (!file || videoBusy.value) return;
  videoBusy.value = true;
  error.value = "";
  try {
    await api.playVideo(file);
    retryStream();
  } catch (e) {
    error.value = e instanceof Error && e.message ? e.message : "Could not play this video.";
  } finally {
    videoBusy.value = false;
  }
}

async function backToCamera() {
  if (videoBusy.value) return;
  videoBusy.value = true;
  error.value = "";
  try {
    await api.stopVideo();
    retryStream();
  } catch {
    error.value = "Could not switch back to the camera. Try again.";
  } finally {
    videoBusy.value = false;
  }
}

async function checking() {
  const id = status.value?.event_id;
  if (!id || busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await api.review(id, "checking");
    acked.value = id;
    await refresh();
  } catch {
    error.value = "Could not save acknowledgement. Try again.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <AppHeader />
  <main class="page live">
    <section aria-label="Live camera" class="main-col">
      <div v-if="state === 'theft'" role="alert" class="banner banner-theft">
        <div class="banner-text">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 2 20h20L12 3z" /><path d="M12 10v4" /><path d="M12 17h.01" /></svg>
          <div>
            <div class="banner-title">THEFT ALERT · Product went into a pocket</div>
            <div class="banner-meta">{{ meta }} · snapshot saved</div>
          </div>
        </div>
        <div class="banner-actions">
          <RouterLink v-if="status?.event_id" class="btn-outline-light" :to="{ name: 'event', params: { id: status.event_id } }">View snapshot</RouterLink>
          <button v-if="acked !== status?.event_id" type="button" class="btn-white" :disabled="busy" @click="checking">
            {{ busy ? "Saving…" : "I am checking" }}
          </button>
          <span v-else class="acked">Staff notified</span>
        </div>
      </div>
      <div v-else-if="state === 'normal'" role="status" class="banner banner-normal">
        <div class="banner-text">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10" /><path d="m7.5 12.5 3 3 6-6.5" /></svg>
          <div>
            <div class="banner-title">NORMAL · Product placed in the basket</div>
            <div class="banner-meta">{{ meta }}</div>
          </div>
        </div>
      </div>
      <div v-else role="status" class="banner" :class="state === 'watching' || state === 'starting' ? 'banner-watching' : 'banner-offline'">
        <div class="banner-text">
          <div>
            <div class="banner-title">{{ state === "watching" ? "Watching" : status?.message ?? "Connecting…" }}</div>
            <div class="banner-meta">{{ meta }}</div>
          </div>
        </div>
      </div>

      <p v-if="error" role="alert" class="error-bar">{{ error }}</p>

      <div class="feed" :class="{ 'feed-theft': state === 'theft', 'feed-normal': state === 'normal' }">
        <img
          v-if="!streamError"
          :src="streamSrc"
          alt="Live shop camera with the shelf area, basket zone and hand path drawn on top"
          @error="streamError = true"
        />
        <div v-else class="stream-down">
          <p>Camera stream unavailable.</p>
          <button type="button" class="btn-white" @click="retryStream">Reconnect stream</button>
        </div>
        <template v-if="isMock">
          <div class="shade"></div>
          <div class="zone basket"><span>BASKET ZONE</span></div>
          <div class="zone person"><span>person 0.93</span></div>
          <span class="kp" style="left: 35.3%; top: 63.1%"></span>
          <span class="kp" style="left: 41.5%; top: 62.7%"></span>
          <span class="kp wrist" style="left: 44%; top: 59.1%"></span>
          <span class="kp wrist" style="left: 32.8%; top: 68.9%"></span>
          <span class="tag" style="left: 49.5%; top: 61%">hip / pocket</span>
          <div v-if="state === 'theft'" class="item item-theft"><span>bottle · lost at pocket</span></div>
          <div v-if="state === 'normal'" class="item item-normal"><span>bottle · in basket</span></div>
        </template>
        <span v-if="playingVideo" class="rec">VIDEO · {{ status?.video }}</span>
        <span v-else class="rec"><span class="rec-dot"></span>REC · {{ status?.camera?.toUpperCase() ?? "CAM" }}</span>
      </div>

      <div class="source-bar">
        <p class="muted source-text">
          {{ playingVideo ? `Playing a video file: ${status?.video}. Detection runs on it like a live camera.` : "Test detection on a recorded video instead of the camera." }}
        </p>
        <input ref="videoInput" type="file" accept="video/mp4,video/x-msvideo,video/quicktime,video/x-matroska,video/webm,.mp4,.avi,.mov,.mkv,.webm" class="visually-hidden" tabindex="-1" aria-hidden="true" @change="playVideo" />
        <div class="source-actions">
          <button type="button" class="sound-btn" :disabled="videoBusy" @click="videoInput?.click()">
            {{ videoBusy ? "Uploading…" : playingVideo ? "Play another video" : "Play a video file" }}
          </button>
          <button v-if="playingVideo" type="button" class="sound-btn" :disabled="videoBusy" @click="backToCamera">Back to camera</button>
        </div>
      </div>

      <div v-if="isMock" class="demo-bar">
        <div class="muted demo-text">Demo: simulate what the customer does with the product.</div>
        <div class="demo-controls">
          <div role="group" aria-label="Simulate customer action" class="demo-buttons">
            <button type="button" :class="state === 'normal' ? 'seg on' : 'seg'" :aria-pressed="state === 'normal'" @click="simulate('normal')">Put in basket</button>
            <button type="button" :class="state === 'theft' ? 'seg on' : 'seg'" :aria-pressed="state === 'theft'" @click="simulate('theft')">Put in pocket</button>
          </div>
          <button type="button" class="sound-btn" :aria-pressed="!muted" @click="toggleMute">
            {{ muted ? "Sound off" : "Sound on" }}
          </button>
        </div>
      </div>
      <div v-else class="legend-row">
        <p class="muted legend">Blue: shelf area · Amber: basket zone · Line: the hand's path · Grey: pocket areas.</p>
        <button type="button" class="sound-btn" :aria-pressed="!muted" @click="toggleMute">
          {{ muted ? "Sound off" : "Sound on" }}
        </button>
      </div>
    </section>

    <aside aria-label="Status and recent alerts" class="side">
      <div class="card">
        <h2 class="label">Detection pipeline</h2>
        <ul class="rows">
          <li><span>Person</span><span class="ok">{{ status && status.people > 0 ? "tracked" : "—" }}</span></li>
          <li><span>Wrists and hips</span><span class="ok">{{ status && status.people > 0 ? "tracked" : "—" }}</span></li>
          <li><span>Last hand path</span><b>{{ lastPath }}</b></li>
          <li><span>Speed</span><b>{{ status ? status.fps.toFixed(1) + " FPS" : "—" }}</b></li>
        </ul>
      </div>

      <div class="card">
        <h2 class="label">Today</h2>
        <div class="stats">
          <div class="stat"><div class="num display">{{ today.normal }}</div><div class="cap">Normal</div></div>
          <div class="stat stat-red"><div class="num display">{{ today.theft }}</div><div class="cap">Theft alerts</div></div>
          <div class="stat"><div class="num display">{{ today.false_alarm }}</div><div class="cap">False alarm</div></div>
        </div>
      </div>

      <div class="card">
        <div class="head-row">
          <h2 class="label">Recent alerts</h2>
          <RouterLink :to="{ name: 'events', query: { filter: 'theft' } }" class="view-all">View all</RouterLink>
        </div>
        <ul class="recent">
          <li v-for="e in recent" :key="e.id">
            <RouterLink :to="{ name: 'event', params: { id: e.id } }" class="recent-link">
              <span class="thumb"><img v-if="e.snapshot_url" :src="e.snapshot_url" alt="" /></span>
              <span class="recent-text">
                <span class="recent-title">{{ e.note ? `${e.note} into pocket` : "Into pocket" }}</span>
                <span class="recent-meta">{{ e.shelf }} · {{ shortTime(e.ts) }}</span>
              </span>
            </RouterLink>
            <StatusBadge :event="e" />
          </li>
          <li v-if="!recent.length" class="muted">No theft alerts yet.</li>
        </ul>
      </div>
    </aside>
  </main>
</template>

<style scoped>
.live {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  align-items: flex-start;
}
.main-col {
  flex: 999 1 620px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.side {
  flex: 1 1 300px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* banner */
.banner {
  color: #fff;
  border-radius: 12px;
  padding: 14px 18px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  transition: background-color 0.25s ease, box-shadow 0.25s ease;
}
.banner-theft {
  background: var(--red);
  box-shadow: 0 6px 20px rgba(193, 18, 31, 0.28);
  animation: alert-in 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}
.banner-normal {
  background: var(--green);
  animation: alert-in 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}
.banner-watching {
  background: var(--ink);
}
.banner-offline {
  background: var(--muted-2);
}
.banner-text {
  display: flex;
  align-items: center;
  gap: 12px;
}
.banner-title {
  font-weight: 700;
  font-size: 17px;
}
.banner-meta {
  font-size: 13px;
  opacity: 0.9;
}
.banner-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
.btn-outline-light {
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.7);
  text-decoration: none;
  font-size: 14px;
  font-weight: 600;
  padding: 12px 14px;
  border-radius: 8px;
}
.btn-white {
  background: #fff;
  color: var(--red);
  border: 0;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 600;
  padding: 12px 16px;
  min-height: 44px;
}
.acked {
  font-size: 14px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.18);
  padding: 10px 14px;
  border-radius: 8px;
}

/* feed */
.feed {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: var(--ink-deep);
  border-radius: 14px;
  overflow: hidden;
  border: 2px solid transparent;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
}
.feed-theft {
  border-color: #ff4d5a;
  box-shadow: 0 0 0 4px rgba(255, 77, 90, 0.2);
}
.feed-normal {
  border-color: #3fd0a0;
  box-shadow: 0 0 0 4px rgba(63, 208, 160, 0.16);
}
.feed > img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.shade {
  position: absolute;
  inset: 0;
  background: rgba(11, 20, 38, 0.18);
}
.zone,
.item {
  position: absolute;
  border-radius: 6px;
}
.zone span,
.item span {
  position: absolute;
  left: -2px;
  white-space: nowrap;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 6px;
}
.basket {
  left: 28.5%;
  top: 68%;
  width: 9.3%;
  height: 19%;
  border: 2px dashed var(--amber);
  background: rgba(252, 163, 17, 0.12);
}
.basket span {
  top: -22px;
  background: var(--amber);
  color: var(--ink);
  border-radius: 4px 4px 0 0;
}
.person {
  left: 31%;
  top: 21%;
  width: 17.5%;
  height: 73.5%;
  border: 2px solid #7fb2ff;
}
.person span {
  top: -22px;
  background: #7fb2ff;
  color: var(--ink-deep);
  border-radius: 4px 4px 0 0;
}
.kp {
  position: absolute;
  width: 10px;
  height: 10px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  background: #fff;
  border: 2px solid #7fb2ff;
}
.kp.wrist {
  background: #7fb2ff;
  border-color: #fff;
  box-shadow: 0 0 0 4px rgba(127, 178, 255, 0.32);
  animation: kp-pulse 2s ease-in-out infinite;
}
.tag {
  position: absolute;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  background: rgba(11, 20, 38, 0.78);
  backdrop-filter: blur(4px);
  padding: 2px 7px;
  border-radius: 4px;
}
.item-theft {
  left: 41.6%;
  top: 56%;
  width: 3.6%;
  height: 9%;
  border: 2px solid #ff4d5a;
  background: rgba(255, 77, 90, 0.16);
  box-shadow: 0 0 12px rgba(255, 77, 90, 0.45);
  animation: box-pop 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}
.item-theft span {
  bottom: -24px;
  background: #ff4d5a;
  color: #fff;
  border-radius: 0 0 4px 4px;
}
.item-normal {
  left: 30.5%;
  top: 73%;
  width: 4%;
  height: 8%;
  border: 2px solid #3fd0a0;
  background: rgba(63, 208, 160, 0.16);
  box-shadow: 0 0 12px rgba(63, 208, 160, 0.35);
  animation: box-pop 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}
.item-normal span {
  bottom: -24px;
  background: #3fd0a0;
  color: var(--ink-deep);
  border-radius: 0 0 4px 4px;
}
.rec {
  position: absolute;
  left: 14px;
  top: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
  background: rgba(11, 20, 38, 0.78);
  backdrop-filter: blur(6px);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  padding: 6px 10px;
  border-radius: 6px;
}
.rec-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #ff4d5a;
  animation: rec-pulse 1.6s ease-in-out infinite;
}

@keyframes rec-pulse {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.35;
    transform: scale(0.85);
  }
}

@keyframes kp-pulse {
  0%,
  100% {
    box-shadow: 0 0 0 3px rgba(127, 178, 255, 0.35);
  }
  50% {
    box-shadow: 0 0 0 7px rgba(127, 178, 255, 0.08);
  }
}

@keyframes alert-in {
  from {
    opacity: 0.75;
    transform: translateY(-4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes box-pop {
  from {
    opacity: 0;
    transform: scale(0.92);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  .banner,
  .banner-theft,
  .banner-normal,
  .feed,
  .kp.wrist,
  .item-theft,
  .item-normal,
  .rec-dot {
    animation: none;
    transition: none;
  }
}

/* demo bar */
.demo-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 12px 16px;
}
.demo-text {
  font-size: 14px;
  flex: 1 1 280px;
}
.demo-buttons {
  display: flex;
  gap: 6px;
}
.seg {
  border-radius: 8px;
  font-size: 14px;
  font-weight: 600;
  padding: 10px 16px;
  min-height: 44px;
  background: #fff;
  color: var(--ink);
  border: 1px solid var(--control);
}
.seg.on {
  background: var(--ink);
  color: #fff;
  border-color: var(--ink);
}
.legend {
  margin: 0;
  font-size: 13px;
}

/* sidebar */
.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 14px;
}
.rows li {
  display: flex;
  justify-content: space-between;
}
.ok {
  font-weight: 600;
  color: var(--green);
}
.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.stat {
  background: var(--bg);
  border-radius: 10px;
  padding: 12px;
}
.stat-red {
  background: var(--red-bg);
}
.num {
  font-size: 28px;
}
.stat-red .num {
  color: var(--red);
}
.cap {
  font-size: 12px;
  color: var(--muted);
}
.head-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}
.view-all {
  font-size: 14px;
  font-weight: 600;
}
.recent {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.recent li {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}
.recent-link {
  display: flex;
  gap: 12px;
  align-items: center;
  text-decoration: none;
  flex: 1;
  min-width: 0;
}
.thumb {
  width: 64px;
  height: 44px;
  border-radius: 6px;
  background: var(--ink-deep);
  overflow: hidden;
  flex-shrink: 0;
}
.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.recent-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.recent-title {
  font-size: 14px;
  font-weight: 600;
}
.recent-meta {
  font-size: 12px;
  color: var(--muted);
}
.error-bar {
  background: var(--red-bg);
  color: var(--red-ink);
  padding: 12px 14px;
  border-radius: 10px;
  margin: 0;
  font-size: 14px;
}
.stream-down {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: var(--on-ink-muted);
  font-size: 15px;
}
.stream-down p {
  margin: 0;
}
.demo-controls,
.legend-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.source-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px 14px;
}
.source-text {
  margin: 0;
  font-size: 13px;
  flex: 1 1 260px;
  overflow-wrap: anywhere;
}
.source-actions {
  display: flex;
  gap: 8px;
}
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
.sound-btn {
  background: #fff;
  color: var(--ink);
  border: 1px solid var(--control);
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  padding: 8px 12px;
  min-height: 40px;
}
button:disabled {
  opacity: 0.65;
  cursor: wait;
}

@media (max-width: 680px) {
  .live {
    gap: 16px;
  }
  .banner {
    padding: 12px 14px;
  }
  .banner-actions {
    width: 100%;
  }
  .banner-actions > * {
    flex: 1;
    text-align: center;
    justify-content: center;
  }
  .num {
    font-size: 22px;
  }
  .stat {
    padding: 10px;
  }
}
</style>
