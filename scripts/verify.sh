#!/usr/bin/env bash
# The only verification entry point. Stops at the first failing step with a non-zero exit code.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

step() { printf '\n==> %s\n' "$1"; }

step "1/5 ruff (backend, tests/e2e)"
(cd backend && uv run ruff check . ../tests/e2e && uv run ruff format --check . ../tests/e2e)

step "2/5 pytest (backend)"
(cd backend && uv run pytest -q)

step "3/5 tsc --noEmit (frontend)"
(cd frontend && npx tsc --noEmit)

step "4/5 vite build (frontend)"
(cd frontend && npx vite build)

step "5/5 e2e (agent-browser + Chrome)"
(cd backend && uv run python "$ROOT/tests/e2e/run_e2e.py")

printf '\nverify.sh: all steps passed\n'
