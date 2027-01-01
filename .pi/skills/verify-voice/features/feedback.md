# Practice feedback

After a recording is saved, the 练声反馈 panel fills three columns side by side. 专业库数值 shows HNR, spectral slope, voiced time and breathiness from HNR. Gemini 判断 shows 气息, 闭合, 漏气, 声区 and 挤嗓子 with a note. For now every value is marked （模拟）. 分歧 says whether the library and the model agree on breathiness, or shows `不确定` when they disagree.

## Sub-features

- `fb-auto`: feedback starts by itself when a clip is saved. No button is involved.
- `fb-library`: HNR and slope in dB. For the 440 Hz fixture, HNR is about 92–96 dB and breathiness is `没有`.
- `fb-model`: five judgements plus 说明. 声区 is one of 真声, 混声 or 假声, and the mock marks every value （模拟）.
- `fb-cross`: when both sides agree on breathiness, 分歧 shows the level and `方向一致`. When they disagree in direction, it shows `不确定` and `方向不一致`.
- `fb-columns`: the three columns sit side by side, the values line up, and nothing is cut off.

## How to get to it (user POV)

- Save a recording (see [recording](./recording.md)). The panel updates by itself.

## Driving it with agent-browser

Preconditions:

- This continues from the `rec-save` journey in [recording](./recording.md), on the same page, with `<name>` known.

- **Wait for result.** Run `agent-browser wait --fn "document.querySelector('#feedback').dataset.state === 'done'" --timeout 30000`, then `agent-browser get text "#feedback-status"`. It returns `<name>.wav 的反馈`.
- **Read columns.** Run `agent-browser eval "JSON.stringify(['fb-library','fb-model','fb-cross'].map(id=>[...document.querySelectorAll('#'+id+' .fb-row')].map(r=>r.textContent)))"`.
  - 专业库: `谐噪比 HNR` above 18 dB, `频谱斜率` in dB, and `漏气（按 HNR）没有`.
  - Gemini: the keys 气息, 闭合, 漏气, 声区, 挤嗓子 and 说明, with 说明 containing `模拟`.
  - 分歧: `漏气没有` and a note containing `方向一致`.
- **Proof.** Run `agent-browser snapshot -i > "$VERIFY_EVIDENCE/fb-columns.aria.txt"` (it lists the three column headings) and, with `#feedback` scrolled into view, `agent-browser screenshot "$VERIFY_EVIDENCE/feedback.png"`, then ask `view_image.py` for the three column titles, every label and value, and whether anything is cut off or misaligned.

## Gotchas

- The fake mic plays a pure sine, so a browser run can only show the "agree, 没有" path. `不确定`, model failure (no key, timeout, error, `GEMINI_PROVIDER=off`), and the rule that the first model call gets only the audio are proven in `backend/tests/test_feedback.py`.
- A pure sine gives an HNR of about 90 dB or more. Real voices are about 5–30 dB. Do not read the fixture number as a quality signal.
- The HNR bands (< 12 dB 明显, 12–18 dB 轻微, ≥ 18 dB 没有) are unconfirmed starting values. Do not change them while verifying.
- Gemini is never called. A "real Gemini" claim needs `scripts/check-gemini.sh`, which does not exist yet.
