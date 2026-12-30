import { defineConfig } from "vite";

// The Python backend runs on 8710. Both the dev server and `vite preview` (used by the E2E test)
// forward API and WebSocket calls to it.
const proxy = {
  "/api": { target: "http://127.0.0.1:8710", ws: true },
};

export default defineConfig({
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 4173, strictPort: true, proxy },
});
