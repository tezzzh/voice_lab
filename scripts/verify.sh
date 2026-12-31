#!/usr/bin/env bash
# The only verification entry point. Stops at the first failing step with a non-zero exit code.
#
#   ./scripts/verify.sh          full run, about 2.5 min (includes a real 2-minute recording)
#   ./scripts/verify.sh --fast   about 25 s; skips only the 2-minute recording checks
#
# --fast still runs ruff, all pytest, tsc, vite build, and the E2E for page, tuner, keyboard,
# the 3-second recording, and feedback. Skipped checks are printed as [SKIP]. A --fast pass does
# not prove the 2-minute auto-stop or the recording memory/dropout thresholds.
#
# Reports (the tez loop hook judges only these two files, never the exit code or terminal text):
#   artifacts/verify/pytest.xml           JUnit XML from the pytest step
#   artifacts/verify/verify_result.json   written on every exit, pass or fail:
#     {"head","mode","started_at","ended_at","exit_code","e2e":{"expected","passed","failed","skipped"}}
#   e2e numbers come from artifacts/verify/e2e_counts.json (written by run_e2e.py). If the E2E step
#   never ran, expected comes from tests/e2e/checklist.py and every check counts as skipped.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

E2E_ARGS=()
MODE="full"
OUT="$ROOT/artifacts/verify"
mkdir -p "$OUT"
STARTED_AT="$(date -Iseconds)"
HEAD="$(git rev-parse HEAD)"
COUNTS="$OUT/e2e_counts.json"
RESULT="$OUT/verify_result.json"
# Old reports must never be mistaken for this run's.
rm -f "$COUNTS" "$RESULT" "$OUT/pytest.xml" "$OUT"/fail-*.png

write_result() {
  local code=$1 e2e
  set +e
  if [ -s "$COUNTS" ] && e2e=$(jq -ce '{expected, passed, failed, skipped}' "$COUNTS" 2>/dev/null); then
    :
  elif e2e=$(python3 "$ROOT/tests/e2e/checklist.py" "$MODE" 2>/dev/null \
      | jq -ce '{expected, passed, failed, skipped}' 2>/dev/null); then
    :
  else
    e2e='{"expected":null,"passed":0,"failed":0,"skipped":null}'
  fi
  jq -n --arg head "$HEAD" --arg mode "$MODE" --arg started_at "$STARTED_AT" \
    --arg ended_at "$(date -Iseconds)" --argjson exit_code "$code" --argjson e2e "$e2e" \
    '{head: $head, mode: $mode, started_at: $started_at, ended_at: $ended_at,
      exit_code: $exit_code, e2e: $e2e}' > "$RESULT.tmp" && mv "$RESULT.tmp" "$RESULT"
  printf '\nverify.sh: exit %s, wrote %s\n' "$code" "${RESULT#"$ROOT"/}"
}
trap 'write_result $?' EXIT
trap 'exit 143' TERM HUP INT

for arg in "$@"; do
  case "$arg" in
    --fast) E2E_ARGS+=(--fast); MODE="fast" ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg (supported: --fast)" >&2; exit 2 ;;
  esac
done

step() { printf '\n==> %s\n' "$1"; }

step "1/5 ruff (backend, tests/e2e)"
(cd backend && uv run ruff check . ../tests/e2e && uv run ruff format --check . ../tests/e2e)

step "2/5 pytest (backend)"
(cd backend && uv run pytest -q --junitxml=../artifacts/verify/pytest.xml)

step "3/5 tsc --noEmit (frontend)"
(cd frontend && npx tsc --noEmit)

step "4/5 vite build (frontend)"
(cd frontend && npx vite build)

step "5/5 e2e (agent-browser + Chrome, $MODE)"
(cd backend && uv run python "$ROOT/tests/e2e/run_e2e.py" ${E2E_ARGS[@]+"${E2E_ARGS[@]}"})

printf '\nverify.sh: all steps passed (%s)\n' "$MODE"
