<script setup lang="ts">
withDefaults(defineProps<{ size?: number }>(), { size: 32 });
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true">
    <circle cx="16" cy="16" r="14" fill="#FCA311" />
    <circle cx="16" cy="16" r="7" fill="#14213D" />
    <circle cx="18.5" cy="13.5" r="2" fill="#FFFFFF" />
  </svg>
</template>
