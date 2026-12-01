<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";
import { signOut, user } from "../composables/session";
import { useLive } from "../composables/useLive";
import EyeLogo from "./EyeLogo.vue";

const router = useRouter();
const route = useRoute();
const { cameraLabel, offline } = useLive();

async function logout() {
  await signOut();
  router.push({ name: "login" });
}
</script>

<template>
  <header class="top">
    <div class="top-row">
      <RouterLink :to="{ name: 'live' }" class="brand" aria-label="DokanEye home">
        <EyeLogo />
        <span>DokanEye</span>
      </RouterLink>
      <nav aria-label="Main" class="nav">
        <RouterLink :to="{ name: 'live' }" :class="{ active: route.name === 'live' }">Live monitor</RouterLink>
        <RouterLink :to="{ name: 'events' }" :class="{ active: route.name === 'events' || route.name === 'event' }">
          Event log
        </RouterLink>
      </nav>
      <div class="right">
        <div class="cam">
          <span class="dot" :class="{ off: offline }" aria-hidden="true"></span>
          {{ cameraLabel }}
        </div>
        <button type="button" class="signout" @click="logout">{{ user?.username ?? "Owner" }} · Sign out</button>
      </div>
    </div>
  </header>
</template>

<style scoped>
.top {
  background: var(--ink);
  color: #fff;
}
.top-row {
  max-width: 1240px;
  margin: 0 auto;
  padding: 14px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #fff;
  text-decoration: none;
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
}
.nav {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.nav a {
  color: #fff;
  text-decoration: none;
  font-weight: 500;
  font-size: 14px;
  padding: 10px 16px;
  border-radius: 8px;
}
.nav a.active {
  color: var(--ink);
  background: var(--amber);
  font-weight: 600;
}
.right {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.cam {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--on-ink-muted);
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #3fd0a0;
}
.dot.off {
  background: #ff4d5a;
}
.signout {
  color: #fff;
  background: transparent;
  border: 1px solid var(--nav-line);
  font-size: 14px;
  font-weight: 500;
  padding: 10px 14px;
  border-radius: 8px;
  min-height: 44px;
}

@media (max-width: 680px) {
  .top-row {
    padding: 10px 14px;
    gap: 8px 12px;
  }
  .brand {
    font-size: 19px;
    gap: 8px;
  }
  .nav {
    order: 3;
    width: 100%;
  }
  .nav a {
    flex: 1;
    text-align: center;
    padding: 8px 10px;
    font-size: 13px;
  }
  .right {
    gap: 8px;
    margin-left: auto;
  }
  .cam {
    font-size: 12px;
  }
  .signout {
    font-size: 12px;
    padding: 6px 10px;
    min-height: 36px;
  }
}
</style>
