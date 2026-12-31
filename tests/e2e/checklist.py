"""Every E2E check label, per mode. `expected` in verify_result.json is computed from this list.

Each entry is the exact label passed to `check()` (screenshots count too: `screenshot()` records
"screenshot <name> saved"). Labels that run more than once are listed once per run.
When you add, remove, or rename a check, update this list; run_e2e.py fails the run when the
labels that actually ran differ from the list for the mode.
"""

from collections import Counter

BOTH = ("full", "fast")
FULL = ("full",)
FAST = ("fast",)

CHECKS: list[tuple[str, tuple[str, ...]]] = [
    # run_e2e.page_checks
    ("page finished loading", BOTH),
    ("#backend-status shows backend health", BOTH),
    ("no long tasks over 50 ms during load", BOTH),
    ("screenshot home.png saved", BOTH),
    # check_tuner
    ("tuner idle before start", BOTH),
    ("fake mic 440 Hz shows A4", BOTH),
    ("tuner shows Hz near 440", BOTH),
    ("tuner shows ~0 cents", BOTH),
    ("tuner status is 准", BOTH),
    ("tuner latency p95 < 100 ms", BOTH),
    ("tuner keeps replying ~20/s", BOTH),
    ("0 audio dropouts", BOTH),
    ("no long task over 50 ms during 10 s tuner run", BOTH),
    ("still A4 after run", BOTH),
    ("screenshot tuner_a4.png saved", BOTH),
    ("tuner stops", BOTH),
    # check_keyboard
    ("keyboard drawn", BOTH),
    ("45 keys: 27 white, 18 black", BOTH),
    ("range E2-C6", BOTH),
    ("all white keys fit inside the panel", BOTH),
    ("white keys touch without gaps", BOTH),
    ("default octave C3-C5", BOTH),
    ("C3 labelled C, C5 labelled I", BOTH),
    ("screenshot keyboard_default.png saved", BOTH),
    ("mouse click on A4 plays A4", BOTH),
    ("A4 oscillator at 440 Hz", BOTH),
    ("key C plays C3", BOTH),
    ("key Q plays C4", BOTH),
    ("key I plays C5", BOTH),
    ("key F plays C#3", BOTH),
    ("X shifts to C4-C6", BOTH),
    ("after X, key I plays C6", BOTH),
    ("X at the top does nothing", BOTH),
    ("Z Z shifts to E2-C4", BOTH),
    ("key C below E2 plays nothing", BOTH),
    ("key B plays E2", BOTH),
    ("screenshot keyboard_low.png saved", BOTH),
    ("no key left pressed after key-up", BOTH),
    # check_recorder.run + short_clip
    ("timer idle at 0:00", BOTH),
    ("recording starts", BOTH),
    ("short clip saved", BOTH),
    ("WAV file exists in recordings dir", BOTH),
    ("WAV is mono 16-bit 48 kHz", BOTH),
    ("WAV length ~3.0 s", BOTH),
    ("WAV contains the 440 Hz fixture", BOTH),
    ("WAV is not silent", BOTH),
    ("player loads the saved clip", BOTH),
    ("player plays back", BOTH),
    ("screenshot recorder_saved.png saved", BOTH),
    # check_feedback
    ("feedback appears after save", BOTH),
    ("feedback is for the clip just saved", BOTH),
    ("HNR shown and high for a clean tone", BOTH),
    ("spectral slope shown", BOTH),
    ("library breathiness 没有", BOTH),
    ("model column has the 5 judgements and a note", BOTH),
    ("model column says it is simulated", BOTH),
    ("register is one of three", BOTH),
    ("cross-check agrees on breathiness", BOTH),
    ("cross-check explains agreement", BOTH),
    ("screenshot feedback.png saved", BOTH),
    # check_recorder.full_clip (skipped by --fast)
    ("auto-stops at 2:00 and saves", FULL),
    ("timer shows 2:00", FULL),
    ("heap growth over 2-min recording < 20 MB", FULL),
    ("0 audio dropouts during 2-min recording", FULL),
    ("no long task over 50 ms during 2-min recording", FULL),
    ("2-min WAV file exists", FULL),
    ("WAV is mono 16-bit 48 kHz", FULL),
    ("WAV length ~120.0 s", FULL),
    ("WAV contains the 440 Hz fixture", FULL),
    ("WAV is not silent", FULL),
    # check_recorder.run tail
    ("exactly 2 recording(s) saved", FULL),
    ("exactly 1 recording(s) saved", FAST),
    # run_e2e.browser_health_checks
    ("no console errors", BOTH),
    ("no uncaught page errors", BOTH),
    ("no failed network requests", BOTH),
]


def labels(mode: str) -> Counter:
    return Counter(label for label, modes in CHECKS if mode in modes)


def expected(mode: str) -> int:
    return sum(labels(mode).values())


if __name__ == "__main__":
    # verify.sh uses this when the E2E step never ran: `python3 checklist.py <mode>` prints the
    # counts for a run in which no check ran (all expected checks counted as skipped).
    import json
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    n = expected(mode)
    print(json.dumps({"mode": mode, "expected": n, "passed": 0, "failed": 0, "skipped": n}))
