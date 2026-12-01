<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, type EventFilter, type EventList } from "../api";
import AppHeader from "../components/AppHeader.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { confidenceText, dayLabel, time } from "../composables/format";
import { useLive } from "../composables/useLive";

const FILTERS: [EventFilter, string][] = [
  ["all", "All"],
  ["theft", "Theft"],
  ["normal", "Normal"],
  ["false_alarm", "False alarm"],
];
const route = useRoute();
const router = useRouter();
const data = ref<EventList | null>(null);
const loading = ref(false);
const busyId = ref<string | null>(null);
const error = ref("");

const current = computed<EventFilter>(() => {
  const f = String(route.query.filter ?? "all");
  return (FILTERS.some(([k]) => k === f) ? f : "all") as EventFilter;
});

async function load(silent = false) {
  error.value = "";
  if (!silent) loading.value = true;
  try {
    data.value = await api.events(current.value);
  } catch {
    error.value = "Could not load events.";
  } finally {
    loading.value = false;
  }
}
watch(current, () => load(), { immediate: true });
useLive(() => load(true));

async function markFalse(id: string) {
  if (busyId.value) return;
  busyId.value = id;
  error.value = "";
  try {
    await api.review(id, "false_alarm");
    await load(true);
  } catch {
    error.value = "Could not update event. Try again.";
  } finally {
    busyId.value = null;
  }
}
</script>

<template>
  <AppHeader />
  <main class="page events">
    <div class="head">
      <div>
        <h1 class="display">Event log</h1>
        <p class="muted intro">Every time a hand went from the shelf to the basket or a pocket. Check each theft alert with the snapshot before acting.</p>
      </div>
      <div role="group" aria-label="Filter events" class="chips">
        <button
          v-for="[key, label] in FILTERS"
          :key="key"
          type="button"
          class="chip"
          :class="{ on: key === current }"
          :aria-pressed="key === current"
          @click="router.replace({ query: key === 'all' ? {} : { filter: key } })"
        >
          {{ label }} · {{ data?.counts[key] ?? "…" }}
        </button>
      </div>
    </div>

    <p v-if="error" role="alert" class="error">{{ error }}</p>

    <div class="table-box">
      <table>
        <thead>
          <tr>
            <th scope="col">Snapshot</th>
            <th scope="col">Time</th>
            <th scope="col">Product</th>
            <th scope="col">Where it went</th>
            <th scope="col">Result</th>
            <th scope="col">Confidence</th>
            <th scope="col"><span class="sr-only">Action</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="e in data?.items ?? []" :key="e.id">
            <td>
              <div class="thumb" :class="{ red: e.type === 'theft' }">
                <img v-if="e.snapshot_url" :src="e.snapshot_url" alt="" />
                <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#C9D2E3" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2" /><circle cx="12" cy="12.5" r="3.5" /><path d="M8 6l1.5-2h5L16 6" /></svg>
              </div>
            </td>
            <td class="nowrap"><div class="strong">{{ time(e.ts) }}</div><div class="muted small">{{ dayLabel(e.ts) }}</div></td>
            <td>{{ e.note ?? "—" }}</td>
            <td class="where">{{ e.where }}</td>
            <td><StatusBadge :event="e" /></td>
            <td class="num">{{ confidenceText(e) }}</td>
            <td class="actions">
              <RouterLink :to="{ name: 'event', params: { id: e.id } }" class="open">Open</RouterLink>
              <button
                v-if="e.type === 'theft' && (e.status === 'new' || e.status === 'checking')"
                type="button"
                class="mark"
                :disabled="busyId === e.id"
                @click="markFalse(e.id)"
              >
                {{ busyId === e.id ? "Saving…" : "Mark false alarm" }}
              </button>
            </td>
          </tr>
          <tr v-if="loading && !data">
            <td colspan="7" class="muted">Loading events…</td>
          </tr>
          <tr v-else-if="data && !data.items.length">
            <td colspan="7" class="muted">No events here yet.</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="muted foot">{{ api.mode === "mock" ? "Demo data · " : "" }}Snapshots stay on the shop computer.</p>
  </main>
</template>

<style scoped>
.events {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding-top: 28px;
}
.head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
}
h1 {
  margin: 0;
  font-size: 32px;
}
.intro {
  margin: 6px 0 0;
  font-size: 15px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chip {
  border-radius: 999px;
  font-size: 14px;
  font-weight: 600;
  padding: 10px 16px;
  min-height: 44px;
  background: #fff;
  color: var(--ink);
  border: 1px solid var(--control);
}
.chip.on {
  background: var(--ink);
  color: #fff;
  border-color: var(--ink);
}
.error {
  background: var(--red-bg);
  color: var(--red-ink);
  padding: 12px 14px;
  border-radius: 10px;
  margin: 0;
}
.table-box {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  overflow-x: auto;
}
table {
  width: 100%;
  min-width: 860px;
  border-collapse: collapse;
  font-size: 14px;
}
th {
  text-align: left;
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 14px 12px;
  border-bottom: 1px solid var(--line);
}
th:first-child,
td:first-child {
  padding-left: 18px;
}
td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--line-soft);
  vertical-align: middle;
}
.thumb {
  width: 72px;
  height: 48px;
  border-radius: 6px;
  background: var(--ink-deep);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.thumb.red {
  background: #3a0e14;
}
.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.nowrap {
  white-space: nowrap;
}
.strong {
  font-weight: 600;
}
.small {
  font-size: 12px;
}
.where {
  color: var(--muted-2);
}
.num {
  font-variant-numeric: tabular-nums;
}
.actions {
  text-align: right;
  white-space: nowrap;
  padding-right: 18px;
}
.open {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 12px;
  font-size: 13px;
  font-weight: 600;
}
.mark {
  background: #fff;
  color: var(--ink);
  border: 1px solid var(--control);
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  padding: 10px 12px;
  min-height: 44px;
}
.foot {
  margin: 0;
  font-size: 13px;
}

@media (max-width: 720px) {
  .events {
    padding-top: 16px;
    gap: 14px;
  }
  h1 {
    font-size: 24px;
  }
  .chip {
    font-size: 13px;
    padding: 8px 12px;
    min-height: 40px;
  }
  .table-box {
    background: transparent;
    border: 0;
    overflow: visible;
  }
  table {
    min-width: 0;
  }
  thead {
    display: none;
  }
  tbody {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  tbody tr {
    display: grid;
    grid-template-columns: 72px 1fr auto;
    gap: 6px 12px;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 12px;
  }
  td {
    padding: 0;
    border: 0;
  }
  td:first-child {
    padding-left: 0;
    grid-row: 1 / 3;
    align-self: start;
  }
  td:nth-child(2) {
    grid-column: 2;
    grid-row: 1;
  }
  td:nth-child(5) {
    grid-column: 3;
    grid-row: 1;
    justify-self: end;
    align-self: start;
  }
  td:nth-child(3) {
    grid-column: 2 / 4;
    grid-row: 2;
    font-weight: 600;
  }
  td:nth-child(4) {
    grid-column: 1 / 3;
    grid-row: 3;
    font-size: 13px;
  }
  td:nth-child(6) {
    grid-column: 3;
    grid-row: 3;
    justify-self: end;
    font-size: 13px;
    color: var(--muted);
  }
  td.actions {
    grid-column: 1 / 4;
    grid-row: 4;
    display: flex;
    gap: 8px;
    padding: 8px 0 0;
    border-top: 1px solid var(--line-soft);
    text-align: left;
  }
  .open,
  .mark {
    flex: 1;
    justify-content: center;
    text-align: center;
  }
  td[colspan] {
    grid-column: 1 / 4;
    padding: 12px 4px;
  }
}
</style>
