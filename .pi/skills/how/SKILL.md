---
name: how
description: Explain how a subsystem works from the actual code. Use for "how does X work", walkthroughs before a change, and "where should this live" or "which layer owns this" questions. For why it was built this way, read git history instead.
---

# How

Read the code and give a senior engineer who doesn't know this area a mental model accurate enough to start working in it.

## When to use
- "How does X work", "walk me through Y", "what happens when Z runs".
- Before changing unfamiliar code, and for placement, ownership, or layering questions.

## Hard rules
1. Stay read-only. Use `rg`, `find`, and `read`. Do not edit files.
2. If the scope is unclear, state how you read the question in one line and keep going. The user can redirect you.
3. Base every claim on code you opened. Cite it as `path:line`. Mark guesses as guesses.
4. Follow the real runtime path: entry point, the main data shapes, the calls between them, and where state lives and changes.
5. Output, in this order:
   - A one-paragraph summary.
   - The flow as numbered steps with `path:line` references.
   - The key types or data structures.
   - Gotchas and open questions you could not settle from the code.
6. If the user asks you to confirm a behavior by running it, use `./scripts/verify.sh` and follow the verification skill.
