<script setup lang="ts">
import { ref, watch } from "vue";
import { api, ApiError, type DokanEvent, type ReviewStatus } from "../api";
import AppHeader from "../components/AppHeader.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { dayLabel, time } from "../composables/format";

const props = defineProps<{ id: string }>();
const e = ref<DokanEvent | null>(null);
const loading = ref(false);
const missing = ref(false);
const busy = ref(false);
const error = ref("");
const saved = ref(false);

watch(
  () => props.id,
  async (id) => {
    loading.value = true;
    missing.value = false;
    error.value = "";
    saved.value = false;
    try {
      e.value = await api.event(id);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) missing.value = true;
      else error.value = "Could not load this event. Try reloading.";
    } finally {
      loading.value = false;
    }
  },
  { immediate: true },
);

const DECISIONS: [ReviewStatus, string][] = [
  ["checking", "I am checking"],
  ["confirmed", "Confirmed theft"],
  ["false_alarm", "False alarm"],
];

async function decide(status: ReviewStatus) {
  if (!e.value || busy.value) return;
  busy.value = true;
  error.value = "";
  saved.value = false;
  try {
    e.value = await api.review(e.value.id, status);
    saved.value = true;
  } catch {
    error.value = "Could not save your decision. Try again.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <AppHeader />
  <main class="page detail-page">
    <RouterLink :to="{ name: 'events' }" class="back">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6" /></svg>
      Back to event log
    </RouterLink>

    <p v-if="error" role="alert" class="error-bar">{{ error }}</p>

    <div v-if="loading && !e" class="card muted">Loading event…</div>
    <div v-else-if="missing" class="card">This event does not exist.</div>

    <div v-else-if="e" class="detail">
      <section aria-label="Snapshot" class="left">
        <div class="snap">
          <img v-if="e.snapshot_url" :src="e.snapshot_url" alt="Snapshot at the moment the hand reached the pocket area" />
          <div v-else class="snap-empty">No snapshot is kept for normal events.</div>
          <span class="snap-tag">{{ e.camera }} · {{ e.shelf }} · {{ dayLabel(e.ts) }} · {{ time(e.ts) }}</span>
        </div>
        <p class="muted small">Kept on the shop computer; only alert photos leave it, to the owner's own phone and email.</p>

        <div class="card">
          <h2 class="label">What DokanEye saw</h2>
          <ol class="steps">
            <li><span class="n">1</span><span>{{ e.wrist === "right" ? "Right" : "Left" }} hand reached the shelf area</span></li>
            <li><span class="n">2</span><span>The hand moved {{ e.type === "theft" ? "next to the hip, away from the basket zone" : "into the basket zone" }}</span></li>
            <li :class="{ alert: e.type === 'theft' }">
              <span class="n">3</span>
              <span>{{ e.type === "theft" ? "It stayed at the pocket → theft alert" : "Product placed in the basket → normal" }} at {{ time(e.ts) }}</span>
            </li>
          </ol>
        </div>
      </section>

      <aside class="right">
        <div class="card">
          <div class="title-row">
            <h1 class="display">Event #{{ e.id.slice(-4) }}</h1>
            <StatusBadge :event="e" />
          </div>
          <dl class="facts">
            <div><dt>Time</dt><dd>{{ time(e.ts) }}, {{ dayLabel(e.ts).toLowerCase() }}</dd></div>
            <div><dt>Camera</dt><dd>{{ e.camera }} · {{ e.shelf }}</dd></div>
            <div><dt>Product</dt><dd>{{ e.note ?? "—" }}</dd></div>
            <div><dt>Went to</dt><dd>{{ e.where }}</dd></div>
            <div><dt>Confidence</dt><dd>{{ e.level }} · {{ e.confidence.toFixed(2) }}</dd></div>
            <div><dt>Reviewed by</dt><dd>{{ e.reviewed_by ?? "Not yet" }}</dd></div>
          </dl>
        </div>

        <template v-if="e.type === 'theft'">
          <div class="note">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#8A5300" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 8v4" /><path d="M12 16h.01" /></svg>
            <span>Check before acting. Ask the customer politely at the counter. Never accuse anyone based on this alert alone.</span>
          </div>
          <div class="card">
            <h2 class="decide-title">What happened?</h2>
            <div role="group" aria-label="Review decision" class="decisions">
              <button
                v-for="[value, label] in DECISIONS"
                :key="value"
                type="button"
                class="decision"
                :class="{ on: e.status === value, red: value === 'confirmed' }"
                :aria-pressed="e.status === value"
                :disabled="busy"
                @click="decide(value)"
              >
                {{ busy ? "Saving…" : label }}
              </button>
            </div>
            <p v-if="saved" role="status" class="saved">Saved. Thank you for checking.</p>
          </div>
        </template>
      </aside>
    </div>
  </main>
</template>

<style scoped>
.detail-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  min-height: 44px;
  align-self: flex-start;
}
.detail {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  align-items: flex-start;
}
.left {
  flex: 999 1 600px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.right {
  flex: 1 1 320px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.snap {
  position: relative;
  aspect-ratio: 16 / 9;
  background: var(--ink-deep);
  border-radius: 14px;
  overflow: hidden;
}
.snap img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.snap-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--on-ink-muted);
}
.snap-tag {
  position: absolute;
  left: 14px;
  bottom: 12px;
  background: rgba(11, 20, 38, 0.8);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  padding: 6px 10px;
  border-radius: 6px;
}
.small {
  margin: 0;
  font-size: 13px;
}
.steps {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.steps li {
  display: flex;
  gap: 14px;
  align-items: center;
}
.n {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--bg);
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.steps li.alert {
  color: var(--red);
  font-weight: 600;
}
.steps li.alert .n {
  background: var(--red-bg);
}
.title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.title-row h1 {
  margin: 0;
  font-size: 24px;
}
.facts {
  margin: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
  font-size: 14px;
}
.facts dt {
  color: var(--muted);
  font-size: 12px;
}
.facts dd {
  margin: 2px 0 0;
  font-weight: 600;
}
.note {
  background: var(--note-bg);
  color: var(--note-ink);
  border-radius: 14px;
  padding: 16px;
  display: flex;
  gap: 12px;
  font-size: 14px;
  line-height: 1.5;
}
.note svg {
  flex-shrink: 0;
  margin-top: 2px;
}
.decide-title {
  margin: 0 0 12px;
  font-size: 16px;
}
.decisions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.decision {
  width: 100%;
  text-align: left;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 600;
  padding: 12px 16px;
  min-height: 48px;
  background: #fff;
  color: var(--ink);
  border: 1px solid var(--control);
}
.decision.on {
  background: var(--ink);
  color: #fff;
  border-color: var(--ink);
}
.decision.on.red {
  background: var(--red);
  border-color: var(--red);
}
.saved {
  margin: 10px 0 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--green-ink);
}
.error-bar {
  background: var(--red-bg);
  color: var(--red-ink);
  padding: 12px 14px;
  border-radius: 10px;
  margin: 0;
  font-size: 14px;
}
.decision:disabled {
  opacity: 0.65;
  cursor: wait;
}

@media (max-width: 680px) {
  .detail {
    gap: 16px;
  }
  .title-row h1 {
    font-size: 20px;
  }
  .snap-tag {
    left: 10px;
    right: 10px;
    bottom: 10px;
    font-size: 11px;
  }
}
</style>
