# Tuner

The user clicks 开始调音器, sings, and sees the nearest note with its octave number (A3 and A4 are different), the frequency in Hz, the deviation in cents, and 准 (within ±10 cents), 偏高 or 偏低. With silence, unstable pitch, or a note outside E2–C6, no note name appears.

## Sub-features

- `tuner-idle`: before start, the note shows `—` and the status shows `未开始`.
- `tuner-stable`: a steady note shows its name after 3 agreeing 50 ms chunks.
- `tuner-uncertain`: unstable or out-of-range input shows `不确定` with `音高不稳定` or `超出 E2–C6`. Silence shows `—` with `没有检测到声音`.
- `tuner-perf`: latency from sending a chunk to showing the reply, about 20 replies per second, 0 audio dropouts, no long tasks.
- `tuner-stop`: stopping releases the mic and shows `已停止`.

## How to get to it (user POV)

- The 开始调音器 button in the 调音器 panel at the top of the page. Clicking it again (now 停止调音器) stops it.

## Driving it with agent-browser

Preconditions:

- Baseline from the index. The fake mic is a 440 Hz sine.

- **Idle.** Run `agent-browser get text "#tuner-note"` and `agent-browser get text "#tuner-status"`. They return `—` and `未开始`.
- **Start.** Run `agent-browser click "#tuner-toggle"`, then `agent-browser wait --fn "document.querySelector('#tuner-note').textContent === 'A4'" --timeout 10000`. It returns `true`.
- **Stable reading.** Run `get text` on `#tuner-note`, `#tuner-hz`, `#tuner-cents`, `#tuner-status` and `#tuner-toggle`. They return `A4`, `440.0 Hz`, `0 音分` (±1 allowed), `准` and `停止调音器`.
- **Perf.** Let it run for 10 s, then run `agent-browser eval "(()=>{const l=[...window.__voice.tunerLatencyMs].sort((a,b)=>a-b);return JSON.stringify({replies:l.length,p95:l[Math.floor(.95*l.length)],dropouts:window.__voice.audioDropouts})})()"`. Expect `replies` ≥ 150, `p95` < 100 ms (measured about 6 ms), and `dropouts` 0.
- **Proof.** Run `agent-browser snapshot -i > "$VERIFY_EVIDENCE/tuner-stable.aria.txt"` (it lists the `停止调音器` button) and, after `agent-browser eval "document.querySelector('#tuner').scrollIntoView({block:'center'})"` (the hero pushes the panel below the first screen), `agent-browser screenshot "$VERIFY_EVIDENCE/tuner_a4.png"`, then `view_image.py "$VERIFY_EVIDENCE/tuner_a4.png" "调音器显示的大号音名、Hz、音分、状态分别是什么？逐字引用。"`. The answer quotes A4, 440.0 Hz, 0 音分 and 准.
- **Stop.** Run `agent-browser click "#tuner-toggle"`, then `agent-browser get text "#tuner-status"`. It returns `已停止`.

## Gotchas

- The fake mic only plays 440 Hz. `tuner-uncertain`, the 45-note octave accuracy, and the out-of-range cases are proven in pytest only (`backend/tests/test_pitch.py`, `backend/tests/test_tuner.py`), not in the browser. Report them as pytest proof.
- The first reply is always silent, because the 100 ms window is half full. Replies 2 and 3 are `unstable`. Do not read the note before the `wait` returns.
- Latency is measured from the moment the AudioWorklet hands over a chunk. It does not include mic hardware or browser input buffering.
- `tunerLatencyMs` keeps growing until the page reloads. To measure a fresh run, reopen the page.
- If the tuner shows `没有检测到声音` with the fake mic, the config was not loaded or `AudioServiceOutOfProcess` was not disabled. Run `stack.sh doctor` and check `echo $AGENT_BROWSER_CONFIG`.
