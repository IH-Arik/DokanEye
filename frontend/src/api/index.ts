import { httpApi } from "./http";
import { mockApi } from "./mock";
import type { Api } from "./types";

// VITE_API_MODE=mock runs the whole UI without a backend (see .env.development).
export const api: Api = import.meta.env.VITE_API_MODE === "mock" ? mockApi : httpApi;
export * from "./types";
