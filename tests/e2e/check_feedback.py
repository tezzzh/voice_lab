"""Feedback E2E: after a recording is saved, the three columns fill in automatically.

The backend runs with the default GEMINI_PROVIDER=mock, so the model column must say it is
simulated. The fixture is a clean 440 Hz sine, so HNR is high and breathiness is "没有".
The no-key and failure paths are covered by backend/tests/test_feedback.py.
"""

import json

from browser import check, info, js, screenshot, text, wait_js

COLUMNS = """JSON.stringify(Object.fromEntries(['fb-library', 'fb-model', 'fb-cross'].map((id) => [
  id,
  Object.fromEntries([...document.querySelectorAll('#' + id + ' .fb-row')].map((r) => [
    r.querySelector('.fb-label').textContent, r.querySelector('.fb-value').textContent,
  ])),
])))"""


def number(value: str | None) -> float | None:
    try:
        return float((value or "").split()[0])
    except (ValueError, IndexError):
        return None


def run(recording_name: str | None) -> None:
    print("feedback:")
    done = wait_js("document.querySelector('#feedback').dataset.state === 'done'", 30000)
    state = js("document.querySelector('#feedback').dataset.state")
    check(bool(done.get("success")), "feedback appears after save", f"state={state!r}")
    status = text("#feedback-status")
    check(
        recording_name is not None and status == f"{recording_name} 的反馈",
        "feedback is for the clip just saved",
        f"status={status!r}",
    )

    cols = json.loads(js(COLUMNS) or "{}")
    lib = cols.get("fb-library", {})
    model = cols.get("fb-model", {})
    cross = cols.get("fb-cross", {})

    hnr = number(lib.get("谐噪比 HNR"))
    slope = number(lib.get("频谱斜率"))
    info("feedback HNR dB (440 Hz fixture)", hnr)
    info("feedback spectral slope dB (440 Hz fixture)", slope)
    check(hnr is not None and hnr > 18, "HNR shown and high for a clean tone", f"{hnr}")
    check(slope is not None, "spectral slope shown", f"{lib.get('频谱斜率')!r}")
    check(lib.get("漏气（按 HNR）") == "没有", "library breathiness 没有", f"{lib}")

    check(
        set(model) == {"气息", "闭合", "漏气", "声区", "挤嗓子", "说明"},
        "model column has the 5 judgements and a note",
        f"{sorted(model)}",
    )
    check("模拟" in model.get("说明", ""), "model column says it is simulated", f"{model}")
    check(model.get("声区") in ("真声", "混声", "假声"), "register is one of three", f"{model}")

    check(cross.get("漏气") == "没有", "cross-check agrees on breathiness", f"{cross}")
    check("方向一致" in cross.get("说明", ""), "cross-check explains agreement", f"{cross}")
    screenshot("feedback.png", focus="#feedback")
