<script setup lang="ts">
import { computed } from "vue";
import type { DokanEvent } from "../api";
import { badgeOf } from "../composables/format";

const props = defineProps<{ event: DokanEvent }>();
const badge = computed(() => badgeOf(props.event));
</script>

<template>
  <span class="badge" :class="`badge-${badge.key}`">{{ badge.label }}</span>
</template>

<style scoped>
.badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  padding: 4px 8px;
  border-radius: 6px;
  text-transform: uppercase;
  white-space: nowrap;
}
.badge-theft {
  background: var(--red-bg);
  color: var(--red);
}
.badge-confirmed {
  background: var(--red);
  color: #fff;
}
.badge-false_alarm {
  background: var(--line-soft);
  color: var(--muted-2);
}
.badge-normal {
  background: var(--green-bg);
  color: var(--green-ink);
}
.badge-checking {
  background: var(--amber-bg);
  color: var(--amber-ink);
}
</style>
