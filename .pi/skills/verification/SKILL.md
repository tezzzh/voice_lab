---
name: verification
description: Prove a change works by running ./scripts/verify.sh and reporting the real command, exit code, and key output. Use after any code change, before saying a task is done, fixed, or passing.
---

# Verification

Only a real run of `./scripts/verify.sh` can show that a change works. "It compiles", a self-report, or an old log does not count.

## When to use
- After any edit to code, config, or tests, before you report the task as done.
- When the user asks "does it work", "is it fixed", or "are the tests green".

## Hard rules
1. Run `./scripts/verify.sh` from the project root, plus any arguments it takes. Do not swap in an ad-hoc command and call it verification. `--fast` skips the 2-minute recording and is for quick loops only. Report a fast run as fast, and make the last run before "done" or a commit the full one. Modes, the manual stack, and feature recipes are in `.pi/skills/verify-voice/SKILL.md`.
2. Report three things, copied from the real run:
   - Command: the exact command line.
   - Exit code: the value of `$?`. Do not write "passed" without the number.
   - Key output: the lines that show the result or the first failure, quoted as they appear.
3. A non-zero exit code means "not done". Read the failure, fix the root cause, and run the script again. Do not weaken, skip, or delete a check to make it pass.
4. When a check fails, first rule out the way you checked it (wrong directory, stale build, missing env) before you blame the code. For E2E failures, also rule out the browser setup: `AGENT_BROWSER_CONFIG=config/agent-browser.json` loaded, Chrome found (agent-browser's own download, or `AGENT_BROWSER_EXECUTABLE_PATH` if set), port free, fake-mic flags present.
5. If `./scripts/verify.sh` is missing or not executable, say so and stop. Do not create or edit it unless the user asks.
6. Run the script on the current working tree after your last edit. A run from before the edit does not count.
7. Look at every screenshot in `artifacts/verify/` with `~/.pi/agent/skills/view-image/scripts/view_image.py <png> "<question>"`. Ask a question you can check, such as "What note does the tuner show? Quote the text on screen." Report the path and what was seen. Screenshots are supporting evidence; DOM assertions in the script decide pass or fail.
8. Report every performance number next to its threshold, for example `tuner p95 = 42 ms (threshold < 100 ms)`. Thresholds live in `docs/design.md`.
