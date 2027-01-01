# 练声 verification map

This folder is the maintained source for verifying what a user of the 练声 page can do. Read this index first, then use the matching feature file as the recipe. `tests/e2e/check_*.py` automates the same journeys inside `./scripts/verify.sh`. If a recipe and a check disagree, the app changed, so update both.

## Baseline preconditions

- `.pi/skills/verify-voice/scripts/stack.sh up` printed `doctor: usable`. `verify.sh` is not running at the same time.
- `eval "$(.pi/skills/verify-voice/scripts/stack.sh env)"` was run in the same shell.
- `agent-browser open "$VERIFY_URL"` loaded the page and `#backend-status` reads `ok`.
- The fake mic plays a looped 440 Hz sine. No other input exists in this setup.
- Gemini is the mock. A real model is not configured.

## Driving conventions

- Start each recipe on a freshly opened page, unless the recipe says it continues from another one.
- Address elements by id or `data-*` attribute, as listed in each recipe. Do not use coordinates or tab order.
- Click with `agent-browser click "<selector>"`. For keys, use `agent-browser press <key>` (one key per call).
- Read results with `agent-browser get text "<selector>"`. Read numbers with `agent-browser eval "window.__voice..."`.
- Each command in a recipe is literal. Keep the quotes and Chinese strings exactly as written.

## Proof and skip reporting

- Capture each user action and the state it produced, not only the final screen.
- For UI proof, give the DOM text, an accessibility snapshot (`agent-browser snapshot -i > "$VERIFY_EVIDENCE/<feature-id>.aria.txt"`), and a screenshot in `$VERIFY_EVIDENCE` checked with `view_image.py`.
- For a recording, also give the WAV parameters read from the file on disk.
- Name the feature ID (for example `tuner-stable`) with every artifact.
- If a path cannot be reached, report the command you tried and the precondition that was missing. Do not count it as verified through another path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing what the user sees. Four H2 sections follow, in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with agent-browser`, `Gotchas`.

## Features

- [Page load](./page-load.md): the page reaches the backend, shows the hero banner and four idle panels, and loads with no errors.
- [Tuner](./tuner.md): start or stop the mic, see the note with its octave, Hz, cents and 准/偏高/偏低, plus the latency and dropout numbers.
- [Piano keyboard](./keyboard.md): 45 keys from E2 to C6, mouse play, computer-key play, and Z/X octave shift.
- [Practice recording](./recording.md): record, stop or auto-stop at 2:00, save the WAV, play it back.
- [Practice feedback](./feedback.md): three columns that fill in automatically after a recording is saved.

## Screenshot map

The six screenshots that `./scripts/verify.sh` writes to `artifacts/verify/`, and what each must show. The hero banner fills the first screen, so `home.png` is a full-page capture and each panel screenshot scrolls its panel (`focus=` in `tests/e2e/browser.py` `screenshot()`) into view first:

| Screenshot | Feature | Taken after | Must show |
|---|---|---|---|
| `home.png` (full page) | [page load](./page-load.md) `load-backend`, `load-hero`, `load-panels` | `#backend-status` is `ok` | VOICE LAB, title 练声, "后端状态：ok · 请戴耳机", the hero illustration, all four panels, tuner "未开始", button 开始调音器 |
| `tuner_a4.png` | [tuner](./tuner.md) `tuner-stable` | 10 s tuner run | A4, 440.0 Hz, 0 音分, 准, button 停止调音器 |
| `keyboard_default.png` | [keyboard](./keyboard.md) `kb-layout`, `kb-computer` | page load | E2 at far left, C6 at far right, black keys in groups of 2 and 3, blue key letters C…I on C3–C5, "电脑键盘：C3–C5（Z 降八度，X 升八度）" |
| `keyboard_low.png` | [keyboard](./keyboard.md) `kb-octave` | Z, Z | "电脑键盘：E2–C4…", leftmost lettered key is E2 labelled B |
| `recorder_saved.png` | [recording](./recording.md) `rec-save`, `rec-play` | 3 s clip saved | "已停止，已保存 recordings/<name>.wav（3.0 秒）", player 0:03 |
| `feedback.png` | [feedback](./feedback.md) `fb-columns` | 3 s clip analysed | three columns side by side, HNR and slope in dB, every model value marked （模拟）, cross-check "方向一致" |

`recorder_saved.png` and `feedback.png` are centred on different panels since tez-loop-private#20 (before, both were the same viewport image).
