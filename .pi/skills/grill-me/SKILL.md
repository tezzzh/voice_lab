---
name: grill-me
description: Question the user's plan or design one question at a time until it is fully specified, and challenge its premises. Use for "grill me", "poke holes in this", "stress test my plan", or before building something vague or consequential.
---

# Grill me

Find the gaps in a plan before any code is written. Only claims backed by the code or by a real run count.

## When to use
- The user says "grill me", "challenge this", or "what am I missing".
- A request is vague, or a wrong guess would be expensive to undo.

## Hard rules
1. Before you ask anything, restate the goal and the problem in your own words in 2 to 3 sentences. Ask the user to confirm or correct the restatement.
2. Ask one question at a time. For each question, give the answer you would recommend and the reason for it.
3. If the code can answer a question, look it up instead of asking. Cite `path:line`.
4. Name the premise the plan depends on most, then test it directly. For a behavior claim, run `./scripts/verify.sh` and report the command, exit code, and key output.
5. Raise only issues you can show: a code reference, a run, or a concrete failing scenario. Leave out style opinions and vague risks.
6. Do not edit any files. Stop when every open decision has an answer or the user says stop.
7. Finish with a list of the decisions made, the questions still open, and the risks you verified.
