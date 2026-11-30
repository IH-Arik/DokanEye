<script setup lang="ts">
import AppHeader from "../components/AppHeader.vue";
</script>

<template>
  <AppHeader />
  <main class="page">
    <div class="card box">
      <h1 class="display">Page not found</h1>
      <p class="muted">This page does not exist.</p>
      <RouterLink :to="{ name: 'live' }">Go to the live monitor</RouterLink>
    </div>
  </main>
</template>

<style scoped>
.box {
  max-width: 480px;
  margin: 40px auto;
}
h1 {
  margin: 0 0 4px;
}
</style>
