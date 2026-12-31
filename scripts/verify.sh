#!/usr/bin/env bash
# The only verification entry point. Stops at the first failing step with a non-zero exit code.
#
#   ./scripts/verify.sh          full run, about 2.5 min (includes a real 2-minute recording)
#   ./scripts/verify.sh --fast   about 30 s; skips only the 2-minute recording checks
#
# --fast still runs ruff, all pytest, tsc, vite build, and the E2E for page, tuner, keyboard,
# the 3-second recording, and feedback. Skipped checks are printed as [SKIP]. A --fast pass does
# not prove the 2-minute auto-stop or the recording memory/dropout thresholds.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

E2E_ARGS=()
MODE="full"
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
(cd backend && uv run pytest -q)

step "3/5 tsc --noEmit (frontend)"
(cd frontend && npx tsc --noEmit)

step "4/5 vite build (frontend)"
(cd frontend && npx vite build)

step "5/5 e2e (agent-browser + Chrome, $MODE)"
(cd backend && uv run python "$ROOT/tests/e2e/run_e2e.py" ${E2E_ARGS[@]+"${E2E_ARGS[@]}"})

printf '\nverify.sh: all steps passed (%s)\n' "$MODE"
