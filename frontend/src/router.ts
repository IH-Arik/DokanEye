import { createRouter, createWebHistory } from "vue-router";
import { ensureSession } from "./composables/session";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/login", name: "login", component: () => import("./views/LoginView.vue"), meta: { public: true } },
    { path: "/", name: "live", component: () => import("./views/LiveView.vue") },
    { path: "/events", name: "events", component: () => import("./views/EventsView.vue") },
    { path: "/events/:id", name: "event", component: () => import("./views/EventDetailView.vue"), props: true },
    { path: "/:rest(.*)*", name: "not-found", component: () => import("./views/NotFoundView.vue") },
  ],
});

router.beforeEach(async (to) => {
  const u = await ensureSession();
  if (!to.meta.public && !u) return { name: "login", query: { next: to.fullPath } };
  if (to.name === "login" && u) return { name: "live" };
});

router.afterEach((to) => {
  const titles: Record<string, string> = {
    login: "Sign in",
    live: "Live monitor",
    events: "Event log",
    event: "Event detail",
  };
  document.title = `${titles[String(to.name)] ?? "Not found"} · DokanEye`;
});

export default router;
