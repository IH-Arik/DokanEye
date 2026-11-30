<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { api, type DokanEvent, type TodayStats } from "../api";
import { simulate } from "../api/mock";
import AppHeader from "../components/AppHeader.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { shortTime, time } from "../composables/format";
import { useLive } from "../composables/useLive";

const today = ref<TodayStats>({ normal: 0, theft: 0, false_alarm: 0 });
const recent = ref<DokanEvent[]>([]);
const acked = ref<string | null>(null);
const isMock = api.mode === "mock";

async function refresh() {
  [today.value, recent.value] = await Promise.all([
    api.today(),
    api.events("theft", 3).then((r) => r.items),
  ]);
}

const { status } = useLive(() => refresh());
onMounted(refresh);

const state = computed(() => status.value?.state ?? "starting");
const meta = computed(() => {
  const s = status.value;
  return s ? `${s.camera} · ${s.shelf}${s.at ? " · " + time(s.at) : ""}` : "";
});
const lastPath = computed(() =>
  state.value === "theft" ? "shelf → pocket" : state.value === "normal" ? "shelf → basket" : "—",
);

async function checking() {
  const id = status.value?.event_id;
  if (!id) return;
  await api.review(id, "checking");
  acked.value = id;
  refresh();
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
          <button v-if="acked !== status?.event_id" type="button" class="btn-white" @click="checking">I am checking</button>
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

      <div class="feed">
        <img :src="api.streamUrl()" alt="Live shop camera with the shelf area, basket zone and hand path drawn on top" />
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
        <span class="rec"><span class="rec-dot"></span>REC · {{ status?.camera?.toUpperCase() ?? "CAM" }}</span>
      </div>

      <div v-if="isMock" class="demo-bar">
        <div class="muted demo-text">Demo: simulate what the customer does with the product.</div>
        <div role="group" aria-label="Simulate customer action" class="demo-buttons">
          <button type="button" :class="state === 'normal' ? 'seg on' : 'seg'" :aria-pressed="state === 'normal'" @click="simulate('normal')">Put in basket</button>
          <button type="button" :class="state === 'theft' ? 'seg on' : 'seg'" :aria-pressed="state === 'theft'" @click="simulate('theft')">Put in pocket</button>
        </div>
      </div>
      <p v-else class="muted legend">Blue: shelf area · Amber: basket zone · Line: the hand's path · Grey: pocket areas.</p>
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
}
.banner-theft {
  background: var(--red);
}
.banner-normal {
  background: var(--green);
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
}
.tag {
  position: absolute;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  background: rgba(11, 20, 38, 0.7);
  padding: 2px 6px;
  border-radius: 4px;
}
.item-theft {
  left: 41.6%;
  top: 56%;
  width: 3.6%;
  height: 9%;
  border: 3px solid #ff4d5a;
  background: rgba(255, 77, 90, 0.15);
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
  border: 3px solid #3fd0a0;
  background: rgba(63, 208, 160, 0.15);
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
  background: rgba(11, 20, 38, 0.75);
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
</style>
