---
name: verify-voice
description: Drive the 练声 (voice practice) web app in real Chrome with agent-browser and a fake 440 Hz mic, and collect evidence (DOM text, screenshots checked with view_image.py, perf numbers). Use to verify a user-facing feature of this repo (page load, tuner, piano keyboard, recording, feedback), to pick verify.sh --fast vs full, or to clean up ports 8710/4173 (defaults, overridable with VOICE_LAB_BACKEND_PORT/VOICE_LAB_FRONTEND_PORT) after a run.
---

# verify-voice

The app is a local web page. A Python backend (FastAPI, `backend/`) serves `/api/*` on `127.0.0.1:8710`. A built Vite frontend (`frontend/`) is served on `127.0.0.1:4173` and proxies `/api` (including the tuner WebSocket) to the backend port. Chrome is driven with the `agent-browser` CLI, and the microphone is replaced by `tests/fixtures/a4_440hz.wav` (3 s, 440 Hz, looped).

Ports: default 8710/4173, overridable with the environment variables `VOICE_LAB_BACKEND_PORT` and `VOICE_LAB_FRONTEND_PORT`. `verify.sh` (through `tests/e2e/run_e2e.py`), `stack.sh`, and `frontend/vite.config.ts` read the same two variables: the backend port, the `vite preview` port, and the `/api` proxy target all follow them. The dev server stays on 5173. A value that is not a decimal port 1-65535 (for example `abc`, `0x10`, `70000`) makes all three exit with an error before anything starts. The rest of this skill writes 8710 and 4173; read them as the current values of those variables.

This skill adds to `.pi/skills/verification/SKILL.md` and does not replace it. Only `./scripts/verify.sh` decides "done". The manual stack below is for looking at one feature, collecting extra evidence, or debugging a failing E2E check.

## Pick the mode

| Need | Command | Time | Covers |
|---|---|---|---|
| Gate before commit or "done", any change touching recording, memory, or audio capture | `./scripts/verify.sh` | ~2.5 min | everything, including the real 2-minute recording |
| Quick loop while editing | `./scripts/verify.sh --fast` | ~25 s | ruff, all pytest, tsc, vite build, E2E for page, tuner, keyboard, 3 s recording, feedback |
| Look at or debug one feature by hand | `stack.sh up` and the feature recipe | — | what you drive |

- `--fast` prints `[SKIP] 2-min recording (...)` and ends with `E2E PASSED (fast, 1 skipped)` and `verify.sh: all steps passed (fast)`. A fast pass does not prove the 2:00 auto-stop, heap growth < 20 MB, 0 dropouts, or no long task during a 2-minute recording. Report it as fast. The final run before a commit is the full one.
- Exit codes are the same in both modes: 0 pass, 1 check failed, 2 bad argument, 3 servers or browser could not start (usually a port is taken).
- `artifacts/verify/e2e_metrics.json` starts with `"mode"` and `"skipped"`. Quote numbers from it only with that mode.

## Launch (manual stack)

```bash
.pi/skills/verify-voice/scripts/stack.sh up
```

`up` reads the two port variables once and records them in the run folder, so `doctor`, `env` and `down` keep using the ports the run started with. It refuses to start when 8710 or 4173 is taken, and prints the owner. Do not kill that owner unless you started it. It may be a `verify.sh` run or the user's dev server. `up` then runs `uv sync --frozen`, `vite build`, and starts uvicorn and `vite preview --host 127.0.0.1` with a temp `RECORDINGS_DIR` (without `--host`, Node binds `localhost` to `::1` only here and the 127.0.0.1 doctor checks fail). It is ready only when it prints `doctor: usable`.

The stack and `verify.sh` use the same ports, so run them one at a time, or give one of them other ports, for example `VOICE_LAB_BACKEND_PORT=8720 VOICE_LAB_FRONTEND_PORT=4183 ./scripts/verify.sh`. The user's dev server (`npx vite` on 5173, backend on 8710) also takes 8710.

## Doctor

```bash
.pi/skills/verify-voice/scripts/stack.sh doctor
```

Read-only. Run it first whenever something looks off. Every line must be `[OK]`:

- the instance was built from the current git commit. `up` records HEAD and the number of uncommitted files under `backend/`, `frontend/` and `config/`. If HEAD moved, run `down`, then `up`.
- the recorded backend and frontend PIDs own :8710 and :4173
- `/api/health` returns `{"status":"ok"}` through the 4173 proxy
- `/api/keyboard` returns 45 keys
- `/` serves `<title>练声</title>`
- `frontend/dist` is newer than `frontend/src`. If not, the page is stale: run `down`, then `up`.
- WebSocket `/api/tuner` through the proxy returns `stable A4` for 6 × 50 ms of 440 Hz
- `RECORDINGS_DIR` is a temp folder and not the user's `recordings/`
- the fake-mic config and the WAV fixture exist, and `agent-browser` is on PATH

## Drive

```bash
eval "$(.pi/skills/verify-voice/scripts/stack.sh env)"   # AGENT_BROWSER_CONFIG, AGENT_BROWSER_SESSION, VERIFY_URL, VERIFY_EVIDENCE, VERIFY_RECORDINGS
agent-browser open "$VERIFY_URL"
agent-browser wait --fn "document.querySelector('#backend-status').textContent === 'ok'" --timeout 10000
```

- `AGENT_BROWSER_CONFIG=config/agent-browser.json` is required. Without it there is no fake mic. Chrome also needs `--disable-features=AudioServiceOutOfProcess`, which is in that file, or the mic records silence.
- Use the stable handles in `features/`: element ids (`#tuner-toggle`, ...), `data-note="A4"` on piano keys, and `data-state`/`data-ready` flags. `agent-browser snapshot -i` lists buttons by their Chinese names.
- For waits longer than about 50 s, call `wait --fn ... --timeout <ms>` directly. Do not wrap it in a shorter outer timeout.
- `window.__voice` holds measured numbers: `tunerLatencyMs[]`, `audioDropouts`, `playedNotes[]`, `lastOscillatorHz`. Read them with `agent-browser eval`. Never write to them.

## Evidence

Put everything for a manual run in `$VERIFY_EVIDENCE` (`artifacts/verify-voice/evidence/<run-id>/`). `verify.sh` writes its own to `artifacts/verify/`. Both folders are git-ignored and are never deleted by cleanup.

- **Action and result.** For each step, record the command and the DOM text it produced (`agent-browser get text <sel>`). DOM text decides pass or fail. A screenshot only supports it.
- **Accessibility snapshot.** Next to every screenshot, save `agent-browser snapshot -i > "$VERIFY_EVIDENCE/<feature-id>.aria.txt"`. It records the button names and headings the user saw.
- **Screenshots.** Use `agent-browser screenshot "$VERIFY_EVIDENCE/<name>.png"`, then check each one with `~/.pi/agent/skills/view-image/scripts/view_image.py <png> "<question>"`. Ask questions that can be checked ("quote the note name"). Never use `read` on images. An extension blocks it.
- **Side effects.** A recording must exist as a WAV in `$VERIFY_RECORDINGS` with 48 kHz, mono, 16-bit, and the right length. Check this with Python `wave`, not with the page text alone.
- **Health.** Run `agent-browser errors` and `agent-browser console`. Neither may contain errors. `agent-browser network requests` must have no status >= 400.
- **Perf.** Report every number next to its threshold from `docs/design.md`, for example `tuner p95 = 6.7 ms (threshold < 100 ms)`.
- **Mocks.** Gemini is a mock (`GEMINI_PROVIDER=mock`, the default). Every model value shows "（模拟）". The fake mic replaces only the microphone. Nothing else is stubbed.

## Cleanup

```bash
.pi/skills/verify-voice/scripts/stack.sh down
```

`down` does four things: it closes the agent-browser session, stops only the PIDs that `up` recorded (it checks their command line first), deletes the temp recordings, and checks that :8710 and :4173 are free. It keeps the evidence folder and lists it. Never kill by process name. Run `down` after every failed attempt too.

When `verify.sh` is interrupted (Ctrl-C, timeout), its servers can be left behind. Find them with `lsof -nP -iTCP:8710 -iTCP:4173 -sTCP:LISTEN` and check the command with `ps -o command= -p <pid>`. Stop only the processes from this repo: `.venv/bin/python ... uvicorn app.main:app --port 8710` or `vite preview --host 127.0.0.1 --port 4173` (older runs: `vite preview --port 4173`). Then check that `agent-browser session list` shows no `verify-*` session.

## Feature map

Read [`features/README.md`](features/README.md) before driving. Each feature file is a recipe. A proof that drives only one entry point of a feature is incomplete when the map lists more.

## Stand-in gaps

Every run here uses a stand-in microphone. Each line below is something the stand-in does that a real user's Chrome does not. These steps stay unverified until someone runs with a real mic.

- `--use-fake-ui-for-media-stream` grants the microphone without a prompt. A real user sees a permission prompt and can deny it. The denied path (the status line shows `出错：...`) is never driven.
- `--use-fake-device-for-media-stream` replaces device choice. Chrome's own mic setting and macOS's input device are ignored, so a wrong device (a real user once had Chrome set to the virtual device IdeaShare, which produced an all-zero WAV) cannot happen here.
- `--use-file-for-fake-audio-capture` feeds a clean, looped 440 Hz sine at a fixed level. A real voice has noise, vibrato, onsets and silence. The tuner's octave accuracy on a real voice and real HNR values (5–30 dB instead of about 90 dB) are not observed.
- `--disable-features=AudioServiceOutOfProcess` moves audio capture into the browser process. A user's normal Chrome runs audio out of process.
- `--js-flags=--expose-gc` and `--enable-precise-memory-info` change memory reporting only, so they have no effect on behaviour. They are listed so nobody copies them into a user profile.
- Headphones and Bluetooth input (16 kHz call mode) were never tested.
