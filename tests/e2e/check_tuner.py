"""Tuner E2E: the fake mic plays tests/fixtures/a4_440hz.wav (looped) into the real page.

Thresholds come from docs/design.md:
- tuner latency p95 < 100 ms (chunk sent -> reply shown)
- no long task over 50 ms while the tuner runs for 10 s
- 0 audio dropouts
"""

from browser import check, info, js, screenshot, text, wait_js

LATENCY_P95_MAX_MS = 100
RUN_SECONDS = 10

LONG_TASK_OBSERVER = """(() => {
  window.__longTasks = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) window.__longTasks.push(Math.round(e.duration));
  }).observe({ type: "longtask" });
  return true;
})()"""

COLLECT = """(async () => {
  await new Promise((r) => setTimeout(r, %d));
  const lat = [...window.__voice.tunerLatencyMs].sort((a, b) => a - b);
  const at = (q) => lat[Math.min(lat.length - 1, Math.floor(q * lat.length))];
  const p = (q) => (lat.length ? +at(q).toFixed(1) : null);
  return {
    replies: lat.length,
    p50: p(0.5),
    p95: p(0.95),
    max: lat.length ? +lat[lat.length - 1].toFixed(1) : null,
    dropouts: window.__voice.audioDropouts,
    longTasksMs: window.__longTasks,
  };
})()"""


def run() -> None:
    print("tuner:")
    check(text("#tuner-note") == "—", "tuner idle before start", f"note={text('#tuner-note')!r}")
    js(LONG_TASK_OBSERVER)

    js("document.querySelector('#tuner-toggle').click()")
    shown = wait_js("document.querySelector('#tuner-note').textContent === 'A4'", 10000)
    note = text("#tuner-note")
    check(bool(shown.get("success")) and note == "A4", "fake mic 440 Hz shows A4", f"note={note!r}")
    hz = text("#tuner-hz")
    check(hz is not None and hz.startswith("44"), "tuner shows Hz near 440", f"hz={hz!r}")
    cents = text("#tuner-cents")
    check(cents in ("0 音分", "+1 音分", "-1 音分"), "tuner shows ~0 cents", f"cents={cents!r}")
    check(text("#tuner-status") == "准", "tuner status is 准", f"status={text('#tuner-status')!r}")

    stats = js(COLLECT % (RUN_SECONDS * 1000), timeout=RUN_SECONDS + 30) or {}
    info("tuner replies in run", stats.get("replies"))
    info("tuner latency p50 ms", stats.get("p50"))
    info("tuner latency p95 ms", stats.get("p95"))
    info("tuner latency max ms", stats.get("max"))
    p95 = stats.get("p95")
    check(
        p95 is not None and p95 < LATENCY_P95_MAX_MS,
        f"tuner latency p95 < {LATENCY_P95_MAX_MS} ms",
        f"p95={p95} ms",
    )
    # About 20 replies per second; far fewer means chunks are being lost or the socket stalled.
    replies = stats.get("replies") or 0
    check(replies >= RUN_SECONDS * 15, "tuner keeps replying ~20/s", f"replies={replies}")
    check(stats.get("dropouts") == 0, "0 audio dropouts", f"dropouts={stats.get('dropouts')}")
    long_tasks = stats.get("longTasksMs")
    check(
        long_tasks == [],
        f"no long task over 50 ms during {RUN_SECONDS} s tuner run",
        f"longTasksMs={long_tasks}",
    )
    check(text("#tuner-note") == "A4", "still A4 after run", f"note={text('#tuner-note')!r}")

    screenshot("tuner_a4.png")

    js("document.querySelector('#tuner-toggle').click()")
    stopped = wait_js("document.querySelector('#tuner-status').textContent === '已停止'", 5000)
    check(bool(stopped.get("success")), "tuner stops", f"status={text('#tuner-status')!r}")
