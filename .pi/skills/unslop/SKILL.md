---
name: unslop
description: Remove AI writing patterns from prose without changing its meaning. Use for "unslop", "make this sound human", "tighten this", or before finalizing docs, PR descriptions, commit messages, or replies.
---

# Unslop

Rewrite the text so it reads as plain human writing. Keep the meaning, the facts, and the intended tone.

## When to use
- The user says "unslop", "tighten", or "de-AI this".
- Before finalizing a README, PR description, commit message, or long reply.

## Hard rules
1. Edit only prose. Leave code, commands, paths, numbers, and quoted output byte-identical.
2. Delete openers, closers, and filler: "Great question", "Hope this helps", "It's important to note", "In order to".
3. Use plain words. Drop delve, leverage, robust, pivotal, foster, landscape, crucial, and "serves as". Write "is" or "uses".
4. Drop "not just X, but Y", forced groups of three, trailing "-ing" clauses that add no fact, and stacked hedges. Keep at most one hedge.
5. Replace em dashes with periods or commas. Use straight quotes, sentence-case headings, and no decorative emoji or bold labels.
6. Write one idea per sentence in active voice, and name who does what. Use one term per concept.
7. Swap vague claims for the mechanism, the number, or the source. If there are none, cut the sentence.
8. Return the rewritten text only. Add a change list only if the user asks for one.
