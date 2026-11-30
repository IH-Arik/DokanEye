import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// In dev, /api goes to the FastAPI backend (backend/, port 8000), WebSocket included.
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", ws: true, changeOrigin: false },
    },
  },
});
