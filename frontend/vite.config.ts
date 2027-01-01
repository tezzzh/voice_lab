import { defineConfig } from "vite";

// Read a TCP port from the environment. Unset or empty means the default. Only plain decimal
// 1-65535 without leading zeros is accepted (no "0x10", no "010"), the same rule as
// tests/e2e/run_e2e.py and .pi/skills/verify-voice/scripts/stack.sh.
function portFromEnv(name: string, fallback: number): number {
  const raw = process.env[name] ?? "";
  if (raw === "") return fallback;
  const port = Number(raw);
  if (!/^[1-9][0-9]*$/.test(raw) || port > 65535) {
    throw new Error(`${name}=${JSON.stringify(raw)} is not a valid port (decimal 1-65535)`);
  }
  return port;
}

// The Python backend runs on VOICE_LAB_BACKEND_PORT (default 8710). Both the dev server and
// `vite preview` (used by the E2E test) forward API and WebSocket calls to it. The preview port
// follows VOICE_LAB_FRONTEND_PORT (default 4173); the dev server stays on 5173.
const backendPort = portFromEnv("VOICE_LAB_BACKEND_PORT", 8710);
const frontendPort = portFromEnv("VOICE_LAB_FRONTEND_PORT", 4173);
const proxy = {
  "/api": { target: `http://127.0.0.1:${backendPort}`, ws: true },
};

export default defineConfig({
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: frontendPort, strictPort: true, proxy },
});
