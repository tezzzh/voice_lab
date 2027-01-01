# Practice recording

The user clicks 开始录音, sings, and clicks 停止录音, or the recording stops by itself at 2:00. The clip is saved as `recordings/<YYYYMMDD-HHMMSS>.wav` (48 kHz, mono, 16-bit), the status line names the file, and an audio player appears. Saving also starts the feedback automatically.

## Sub-features

- `rec-idle`: the timer reads `0:00 / 2:00` and the status reads `未开始`.
- `rec-start`: the status reads `录音中` and the timer counts up.
- `rec-save`: on stop the status reads `已停止，已保存 recordings/<name>.wav（<s> 秒）` and the WAV exists on disk with the right format and length.
- `rec-play`: the player loads the saved clip with the right duration and plays it.
- `rec-autostop`: at 2:00 the status reads `到 2 分钟自动停止，已保存 …（120.0 秒）` and the file is exactly 120.00 s.
- `rec-perf`: over a 2-minute recording, heap growth after gc stays under 20 MB, with 0 dropouts and no long task over 50 ms.

## How to get to it (user POV)

- The 开始录音 / 停止录音 button in the 练声录音 panel.
- The player under the status line, after saving.

## Driving it with agent-browser

Preconditions:

- Baseline from the index. `$VERIFY_RECORDINGS` is the temp folder from `stack.sh env` and is empty.

- **Start.** Run `agent-browser click "#record-toggle"`, then `agent-browser wait --fn "document.querySelector('#record-status').textContent === '录音中'" --timeout 10000`.
- **Record about 3 s.** Run `agent-browser wait --fn "document.querySelector('#record-timer').textContent.startsWith('0:03')" --timeout 10000`.
- **Stop and save.** Run `agent-browser click "#record-toggle"`, then `agent-browser wait --fn "document.querySelector('#record-status').textContent.includes('已保存')" --timeout 15000`. Then `get text "#record-status"` returns `已停止，已保存 recordings/<name>.wav（3.0 秒）`.
- **File on disk.** Run `ls "$VERIFY_RECORDINGS"`, which shows one `<name>.wav`. Then run `backend/.venv/bin/python -c "import wave,sys; w=wave.open(sys.argv[1]); print(w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()/w.getframerate())" "$VERIFY_RECORDINGS/<name>.wav"`. It prints `1 2 48000 3.0` (±0.15 s).
- **Playback.** Run `agent-browser eval "document.querySelector('#record-player').duration"`, which returns about `3`. Then run `agent-browser eval "(async()=>{const p=document.querySelector('#record-player');p.muted=true;await p.play();await new Promise(r=>setTimeout(r,600));return p.currentTime})()"`, which returns more than `0.3`.
- **Proof.** Run `agent-browser snapshot -i > "$VERIFY_EVIDENCE/rec-save.aria.txt"` (it lists the `开始录音` button again) and, with `#recorder` scrolled into view, `agent-browser screenshot "$VERIFY_EVIDENCE/recorder_saved.png"`, then ask `view_image.py` for the button text, the timer, the status line and the player duration.
- **Auto-stop (full mode only).** Click `#record-toggle`. Run `agent-browser wait --fn "document.querySelector('#record-status').textContent.includes('已保存')" --timeout 150000` directly, with no shorter outer timeout. The status starts with `到 2 分钟自动停止`, the timer reads `2:00 / 2:00`, and the file is 120.00 s and about 10.99 MB.

## Gotchas

- The backend writes to `RECORDINGS_DIR`. `stack.sh` and `verify.sh` both point it at a temp folder. Never verify against the user's `recordings/`, and never delete from it.
- `./scripts/verify.sh --fast` skips `rec-autostop` and `rec-perf` and prints `[SKIP]`. Only a full run proves them.
- `heap growth` needs `--js-flags=--expose-gc` and `--enable-precise-memory-info`. Both are in `config/agent-browser.json`. Without them `gc` is undefined and the numbers are coarse.
- The player test mutes playback. The muted speaker icon in the screenshot is expected.
- Clips under 0.5 s, over 120 s, or over 16 MB are rejected by the backend with a message in the status line. Those limits are proven in `backend/tests/test_recordings.py`.
- With a real mic, an all-zero WAV means Chrome used a silent input device (Chrome mic setting or a virtual device). The fake mic cannot show this.
