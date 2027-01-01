#!/usr/bin/env bash
# Manual verification stack for the voice-practice app. Uses the same ports as scripts/verify.sh,
# so only one of the two can run at a time. Run from anywhere; paths resolve from this file.
# Ports default to 8710 (backend) and 4173 (vite preview); override them with
# VOICE_LAB_BACKEND_PORT and VOICE_LAB_FRONTEND_PORT (decimal 1-65535). 'up' records the ports
# it used, and doctor/down reuse them.
#
#   stack.sh up       build the frontend, start backend and vite preview with a temp
#                     RECORDINGS_DIR, then run doctor
#   stack.sh doctor   read-only: is the running instance ours, current, and usable?
#   stack.sh env      print export lines for agent-browser: eval "$(stack.sh env)"
#   stack.sh down     close the browser session, stop only the PIDs this script started,
#                     delete the temp recordings, keep the evidence folder
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
RUN="$ROOT/artifacts/verify-voice/run"

die() { echo "stack: $*" >&2; exit 1; }

# Unset or empty means the default. Only plain decimal 1-65535 without leading zeros is accepted
# (no "0x10", no "010"), the same rule as frontend/vite.config.ts and tests/e2e/run_e2e.py.
port_from_env() {
  local name="$1" default="$2" raw="${!1:-}"
  [ -z "$raw" ] && { echo "$default"; return 0; }
  [[ "$raw" =~ ^[1-9][0-9]{0,4}$ ]] && [ "$raw" -le 65535 ] \
    || die "$name='$raw' is not a valid port (decimal 1-65535)"
  echo "$raw"
}

# A running instance keeps the ports it was started with, whatever the environment says now.
if [ -f "$RUN/backend_port" ] && [ -f "$RUN/frontend_port" ]; then
  BACKEND_PORT="$(cat "$RUN/backend_port")"
  FRONTEND_PORT="$(cat "$RUN/frontend_port")"
else
  BACKEND_PORT="$(port_from_env VOICE_LAB_BACKEND_PORT 8710)" || exit 1
  FRONTEND_PORT="$(port_from_env VOICE_LAB_FRONTEND_PORT 4173)" || exit 1
fi
# vite.config.ts reads these for the preview port and the /api proxy target.
export VOICE_LAB_BACKEND_PORT="$BACKEND_PORT" VOICE_LAB_FRONTEND_PORT="$FRONTEND_PORT"
URL="http://127.0.0.1:$FRONTEND_PORT"
listener() { lsof -nP -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null | head -1 || true; }
state() { cat "$RUN/$1" 2>/dev/null || true; }
alive() { [ -n "$1" ] && kill -0 "$1" 2>/dev/null; }
command_of() { ps -o command= -p "$1" 2>/dev/null || true; }

up() {
  [ -d "$RUN" ] && die "a run already exists ($RUN). Run 'stack.sh down' first."
  for port in $BACKEND_PORT $FRONTEND_PORT; do
    owner="$(listener "$port")"
    [ -n "$owner" ] && die "port $port is used by pid $owner: $(command_of "$owner" | cut -c1-100). Not started by stack.sh; do not kill it blindly (verify.sh may be running)."
  done

  id="$(date +%Y%m%d-%H%M%S)"
  evidence="$ROOT/artifacts/verify-voice/evidence/$id"
  recordings="$(mktemp -d -t voice-verify-recordings)"
  mkdir -p "$RUN" "$evidence"
  echo "$id" > "$RUN/run_id"
  echo "$evidence" > "$RUN/evidence_dir"
  echo "$recordings" > "$RUN/recordings_dir"
  echo "$BACKEND_PORT" > "$RUN/backend_port"
  echo "$FRONTEND_PORT" > "$RUN/frontend_port"
  git -C "$ROOT" rev-parse --short HEAD > "$RUN/commit"
  git -C "$ROOT" status --porcelain -- backend frontend config | wc -l | tr -d " " > "$RUN/dirty"

  (cd "$ROOT/backend" && uv sync --frozen -q)
  (cd "$ROOT/frontend" && npx vite build > "$evidence/vite-build.log" 2>&1) \
    || die "vite build failed, see $evidence/vite-build.log"

  # Start the real binaries (not 'uv run' / 'npx') and 'exec' them, so the PID recorded with $!
  # is the process that owns the port. 'doctor' checks exactly that.
  cd "$ROOT/backend"
  RECORDINGS_DIR="$recordings" nohup bash -c 'exec .venv/bin/python -m uvicorn app.main:app --port "$0"' \
    "$BACKEND_PORT" > "$evidence/backend.log" 2>&1 &
  echo $! > "$RUN/backend.pid"
  cd "$ROOT/frontend"
  # Bind IPv4 explicitly: URL and the doctor use 127.0.0.1, and Node resolves vite's default
  # "localhost" to ::1 only on this machine (same fix as tests/e2e/run_e2e.py).
  nohup bash -c 'exec node_modules/.bin/vite preview --host 127.0.0.1 --port "$0" --strictPort' \
    "$FRONTEND_PORT" > "$evidence/frontend.log" 2>&1 &
  echo $! > "$RUN/frontend.pid"
  cd "$ROOT"

  for _ in $(seq 1 100); do
    [ -n "$(listener $BACKEND_PORT)" ] && [ -n "$(listener $FRONTEND_PORT)" ] && break
    sleep 0.2
  done
  echo "stack: started run $id"
  doctor
}

doctor() {
  [ -d "$RUN" ] || { echo "doctor: no run started by stack.sh ($RUN missing). Run 'stack.sh up'."; exit 1; }
  fail=0
  ok() { echo "  [OK]   $*"; }
  bad() { echo "  [FAIL] $*"; fail=1; }
  echo "doctor: run $(state run_id) (backend :$BACKEND_PORT, frontend :$FRONTEND_PORT)"
  head="$(git -C "$ROOT" rev-parse --short HEAD)"
  [ "$head" = "$(state commit)" ] && ok "built from commit $head ($(state dirty) uncommitted app files at launch)" \
    || bad "HEAD is $head but this instance was built from $(state commit). Run down, then up."

  for pair in "backend:$BACKEND_PORT" "frontend:$FRONTEND_PORT"; do
    name="${pair%%:*}"; port="${pair##*:}"; pid="$(state "$name.pid")"
    if alive "$pid" && [ "$(listener "$port")" = "$pid" ]; then
      ok "$name pid $pid owns :$port"
    else
      bad "$name: pid '$pid' alive=$(alive "$pid" && echo yes || echo no), :$port owner='$(listener "$port")'"
    fi
  done

  health="$(curl -s -m 3 "$URL/api/health" || true)"
  [ "$health" = '{"status":"ok"}' ] && ok "GET /api/health via :$FRONTEND_PORT proxy -> $health" \
    || bad "GET /api/health -> '$health'"

  keys="$(curl -s -m 3 "$URL/api/keyboard" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["keys"]))' 2>/dev/null || true)"
  [ "$keys" = "45" ] && ok "GET /api/keyboard -> 45 keys" || bad "GET /api/keyboard -> '$keys' keys"

  curl -s -m 3 "$URL/" | grep -q '<title>练声</title>' && ok "page / serves <title>练声</title>" \
    || bad "page / does not serve the app"

  newer="$(find "$ROOT/frontend/src" "$ROOT/frontend/index.html" -newer "$ROOT/frontend/dist/index.html" 2>/dev/null | head -1)"
  [ -z "$newer" ] && ok "frontend/dist is newer than frontend/src" \
    || bad "frontend/dist is stale ($newer changed after the build). Run down, then up."

  tuner="$(cd "$ROOT/backend" && .venv/bin/python - "$FRONTEND_PORT" <<'PY' 2>&1 || true
import json, sys
import numpy as np
from websockets.sync.client import connect
t = np.arange(2400) / 48000
chunk = (0.5 * np.sin(2 * np.pi * 440 * t)).astype("<f4").tobytes()
with connect(f"ws://127.0.0.1:{sys.argv[1]}/api/tuner", open_timeout=3) as ws:
    ws.send(json.dumps({"sampleRate": 48000}))
    for _ in range(6):
        ws.send(chunk)
        reply = json.loads(ws.recv(timeout=3))
print(reply.get("status"), reply.get("note"))
PY
)"
  [ "$tuner" = "stable A4" ] && ok "WebSocket /api/tuner via proxy: 6 x 50 ms of 440 Hz -> $tuner" \
    || bad "WebSocket /api/tuner -> '$tuner'"

  rec="$(state recordings_dir)"
  if [ -d "$rec" ] && [ "$rec" != "$ROOT/recordings" ]; then
    ok "RECORDINGS_DIR is temp: $rec"
  else
    bad "RECORDINGS_DIR '$rec' missing or is the user's recordings/"
  fi

  grep -q "AudioServiceOutOfProcess" "$ROOT/config/agent-browser.json" && [ -f "$ROOT/tests/fixtures/a4_440hz.wav" ] \
    && ok "fake-mic config and tests/fixtures/a4_440hz.wav present" \
    || bad "config/agent-browser.json lacks --disable-features=AudioServiceOutOfProcess or the WAV fixture is missing"

  command -v agent-browser > /dev/null && ok "agent-browser $(agent-browser --version 2>/dev/null | head -1)" \
    || bad "agent-browser not on PATH"

  echo "  evidence dir: $(state evidence_dir)"
  [ "$fail" = 0 ] && echo "doctor: usable" || echo "doctor: NOT usable"
  return "$fail"
}

print_env() {
  [ -d "$RUN" ] || die "no run. Run 'stack.sh up' first."
  echo "export AGENT_BROWSER_CONFIG='$ROOT/config/agent-browser.json'"
  echo "export AGENT_BROWSER_SESSION='verify-voice-$(state run_id)'"
  echo "export VERIFY_URL='$URL/'"
  echo "export VERIFY_EVIDENCE='$(state evidence_dir)'"
  echo "export VERIFY_RECORDINGS='$(state recordings_dir)'"
}

stop_pid() {
  pid="$1"; expect="$2"
  alive "$pid" || return 0
  cmd="$(command_of "$pid")"
  case "$cmd" in
    *$expect*) kill "$pid" ;;
    *) echo "stack: pid $pid is no longer ours ($cmd); not killing"; return 0 ;;
  esac
  for _ in $(seq 1 50); do alive "$pid" || return 0; sleep 0.2; done
  kill -9 "$pid" 2>/dev/null || true
}

down() {
  [ -d "$RUN" ] || { echo "stack: nothing to stop ($RUN missing)"; return 0; }
  id="$(state run_id)"; evidence="$(state evidence_dir)"; rec="$(state recordings_dir)"
  (cd "$ROOT" && AGENT_BROWSER_CONFIG="$ROOT/config/agent-browser.json" \
    AGENT_BROWSER_SESSION="verify-voice-$id" agent-browser close > /dev/null 2>&1 || true)
  stop_pid "$(state frontend.pid)" "vite preview"
  stop_pid "$(state backend.pid)" "uvicorn app.main:app"
  case "$rec" in
    *voice-verify-recordings*) rm -rf "$rec" ;;
    *) [ -n "$rec" ] && echo "stack: not deleting unexpected recordings dir '$rec'" ;;
  esac
  rm -rf "$RUN"
  for port in $BACKEND_PORT $FRONTEND_PORT; do
    owner="$(listener "$port")"
    [ -z "$owner" ] && echo "  [OK]   :$port free" || echo "  [WARN] :$port still used by pid $owner"
  done
  echo "stack: stopped run $id; evidence kept in $evidence"
  ls -1 "$evidence"
}

case "${1:-}" in
  up) up ;;
  doctor) doctor ;;
  env) print_env ;;
  down) down ;;
  *) sed -n '2,13p' "$0"; exit 2 ;;
esac
