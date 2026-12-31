"""Recording E2E with the fake mic (looped 440 Hz WAV).

1. Short clip: record ~3 s, stop, check the WAV on disk (48 kHz, mono, 16-bit, ~3 s, 440 Hz)
   and that the page's audio player loads it.
2. Full clip: record until the 2-minute auto-stop. Checks the file is exactly 120 s, and
   design.md's thresholds: JS heap growth < 20 MB, 0 audio dropouts, no long task > 50 ms.

The backend in the E2E run writes to a temp RECORDINGS_DIR (set by run_e2e.py), so the
user's recordings/ folder is never touched.
"""

import json
import os
import wave
from pathlib import Path

import check_feedback
import numpy as np
from browser import check, info, js, screenshot, skip, text, wait_js

HEAP_GROWTH_MAX_MB = 20
SR = 48000


def recordings_dir() -> Path:
    return Path(os.environ["RECORDINGS_DIR"])


def saved_name() -> str | None:
    status = text("#record-status") or ""
    if "recordings/" not in status:
        return None
    return status.split("recordings/")[1].split("（")[0]


def read_wav(path: Path) -> tuple[tuple[int, int, int], float, np.ndarray]:
    with wave.open(str(path)) as wav:
        params = (wav.getnchannels(), wav.getsampwidth(), wav.getframerate())
        frames = wav.getnframes()
        samples = np.frombuffer(wav.readframes(frames), "<i2").astype(np.float32) / 32768
    return params, frames / params[2], samples


def dominant_hz(samples: np.ndarray) -> float:
    """Peak of the spectrum of one second from the middle of the clip."""
    mid = samples.size // 2
    window = samples[mid : mid + SR] * np.hanning(min(SR, samples.size - mid))
    spectrum = np.abs(np.fft.rfft(window))
    return float(np.argmax(spectrum) * SR / window.size)


def check_wav(path: Path, expected_seconds: float, tolerance: float) -> None:
    params, seconds, samples = read_wav(path)
    check(params == (1, 2, SR), "WAV is mono 16-bit 48 kHz", f"channels/bytes/rate={params}")
    check(
        abs(seconds - expected_seconds) <= tolerance,
        f"WAV length ~{expected_seconds} s",
        f"{seconds:.2f} s",
    )
    hz = dominant_hz(samples)
    check(abs(hz - 440) <= 2, "WAV contains the 440 Hz fixture", f"peak={hz:.1f} Hz")
    peak = float(np.max(np.abs(samples)))
    check(peak > 0.05, "WAV is not silent", f"peak amplitude={peak:.3f}")


LONG_TASK_OBSERVER = """(() => {
  window.__recLongTasks = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) window.__recLongTasks.push(Math.round(e.duration));
  }).observe({ type: "longtask" });
  return true;
})()"""

SAVED = "document.querySelector('#record-status').textContent.includes('已保存')"
HEAP_AFTER_GC = "(() => { gc(); return performance.memory.usedJSHeapSize; })()"


def short_clip() -> None:
    js("document.querySelector('#record-toggle').click()")
    started = wait_js("document.querySelector('#record-status').textContent === '录音中'", 10000)
    check(bool(started.get("success")), "recording starts", f"status={text('#record-status')!r}")
    wait_js("document.querySelector('#record-timer').textContent.startsWith('0:03')", 10000)
    js("document.querySelector('#record-toggle').click()")
    saved = wait_js(SAVED, 15000)
    status = text("#record-status")
    check(bool(saved.get("success")), "short clip saved", f"status={status!r}")

    name = saved_name()
    path = recordings_dir() / name if name else None
    check(path is not None and path.exists(), "WAV file exists in recordings dir", str(path))
    if path is None or not path.exists():
        return
    check_wav(path, 3.0, 0.15)

    ready = wait_js("document.querySelector('#record-player').readyState >= 1", 10000)
    duration = js("document.querySelector('#record-player').duration")
    check(
        bool(ready.get("success")) and duration is not None and abs(duration - 3.0) < 0.2,
        "player loads the saved clip",
        f"duration={duration}",
    )
    played = js(
        """(async () => {
          const p = document.querySelector('#record-player');
          p.muted = true;
          await p.play();
          await new Promise((r) => setTimeout(r, 600));
          const t = p.currentTime;
          p.pause();
          p.currentTime = 0;
          return t;
        })()"""
    )
    check(played is not None and played > 0.3, "player plays back", f"currentTime={played}")
    screenshot("recorder_saved.png")
    check_feedback.run(name)


def full_clip() -> None:
    js(LONG_TASK_OBSERVER)
    heap_before = js(HEAP_AFTER_GC)
    js("document.querySelector('#record-toggle').click()")
    wait_js("document.querySelector('#record-status').textContent === '录音中'", 10000)
    # 120 s of recording plus upload time.
    stopped = wait_js(SAVED, 150000)
    status = text("#record-status")
    check(
        bool(stopped.get("success")) and (status or "").startswith("到 2 分钟自动停止"),
        "auto-stops at 2:00 and saves",
        f"status={status!r}",
    )
    timer = text("#record-timer")
    check(timer == "2:00 / 2:00", "timer shows 2:00", f"timer={timer!r}")

    heap_after = js(HEAP_AFTER_GC)
    growth = None
    if isinstance(heap_before, int | float) and isinstance(heap_after, int | float):
        growth = round((heap_after - heap_before) / 1048576, 2)
    info("recording heap growth MB (after gc)", growth)
    check(
        growth is not None and growth < HEAP_GROWTH_MAX_MB,
        f"heap growth over 2-min recording < {HEAP_GROWTH_MAX_MB} MB",
        f"{growth} MB",
    )
    dropouts = js("window.__voice.audioDropouts")
    info("recording audio dropouts", dropouts)
    check(dropouts == 0, "0 audio dropouts during 2-min recording", f"dropouts={dropouts}")
    long_tasks = js("window.__recLongTasks")
    info("recording long tasks ms", long_tasks)
    check(long_tasks == [], "no long task over 50 ms during 2-min recording", f"{long_tasks}")

    name = saved_name()
    path = recordings_dir() / name if name else None
    check(path is not None and path.exists(), "2-min WAV file exists", str(path))
    if path is not None and path.exists():
        check_wav(path, 120.0, 0.001)
        info("2-min WAV size MB", round(path.stat().st_size / 1048576, 2))


def run(fast: bool = False) -> None:
    print("recorder:")
    check(text("#record-timer") == "0:00 / 2:00", "timer idle at 0:00")
    short_clip()
    if fast:
        skip(
            "2-min recording (auto-stop, heap growth, dropouts, long tasks, 120 s WAV)",
            "--fast",
        )
        expected = 1
    else:
        full_clip()
        expected = 2
    files = sorted(p.name for p in recordings_dir().glob("*.wav"))
    check(len(files) == expected, f"exactly {expected} recording(s) saved", json.dumps(files))
