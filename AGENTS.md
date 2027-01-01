# Agent instructions

## Skills

Project skills live in `.pi/skills/`. Read the matching `SKILL.md` before starting the task it covers.

| Skill | File | Use when |
|---|---|---|
| verification | `.pi/skills/verification/SKILL.md` | After any change, before reporting done. Runs `./scripts/verify.sh` and reports the command, exit code, and key output. |
| verify-voice | `.pi/skills/verify-voice/SKILL.md` | Driving the 练声 page in Chrome by hand, choosing `verify.sh --fast` vs full, collecting screenshots, cleaning up ports (default 8710/4173, overridable with `VOICE_LAB_BACKEND_PORT`/`VOICE_LAB_FRONTEND_PORT`). Feature recipes in `features/`. |
| create-verification-skill | `.pi/skills/create-verification-skill/SKILL.md` | Manual only (`/skill:create-verification-skill`). Generates a `verify-<app>` skill from a repo scan. Ported from pstack. |
| maintain-verification-skill | `.pi/skills/maintain-verification-skill/SKILL.md` | Manual only (`/skill:maintain-verification-skill`). Audits a `verify-*` skill and its feature map against the code and a live run. Ported from pstack; runs serially, no subagents. |
| how | `.pi/skills/how/SKILL.md` | "How does X work", walkthroughs, and placement or ownership questions. Read-only. |
| grill-me | `.pi/skills/grill-me/SKILL.md` | Stress-testing a plan or design one question at a time before any code is written. |
| unslop | `.pi/skills/unslop/SKILL.md` | Removing AI writing patterns from docs, PR descriptions, and replies. |

## Hard rules

- Verification goes only through `./scripts/verify.sh`. Never claim a change works without its real exit code.
- Skills run in this single agent. Do not spawn subagents or parallel workers within a single pi session.
