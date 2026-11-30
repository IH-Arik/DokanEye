/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "mock" runs the UI with in-browser fake data; anything else uses the real backend. */
  readonly VITE_API_MODE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
