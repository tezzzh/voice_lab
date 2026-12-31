# Page load

The user opens the page and sees the title 练声, the line "后端状态：ok · 请戴耳机", and four panels: 调音器, 练声录音, 练声反馈, 钢琴键盘. Nothing has asked for the microphone yet. "ok" means the page reached the Python backend through the proxy.

## Sub-features

- `load-backend`: `#backend-status` changes from `检查中` to `ok`. It shows `error` when the backend does not answer.
- `load-panels`: all four panels and their start buttons are present, and nothing is running yet.
- `load-clean`: no console errors, no uncaught errors, no request with status >= 400, and no long task over 50 ms during load.

## How to get to it (user POV)

- Open `http://127.0.0.1:4173/` (manual stack or `verify.sh`) or `http://127.0.0.1:5173/` (the user's `npx vite` dev server) in Chrome.

## Driving it with agent-browser

Preconditions:

- Baseline from the index. The page was opened with `agent-browser open "$VERIFY_URL"` in this session.

- **Backend reached.** Run `agent-browser wait --fn "document.querySelector('#backend-status').textContent !== '检查中'" --timeout 10000`, then `agent-browser get text "#backend-status"`. It returns `ok`.
- **Panels present.** Run `agent-browser snapshot -i > "$VERIFY_EVIDENCE/load-panels.aria.txt"`. The file lists the headings `练声`, `调音器`, `练声录音`, `练声反馈`, `专业库数值`, `Gemini 判断`, `分歧`, `钢琴键盘` and the buttons `开始调音器` and `开始录音`.
- **Idle state.** Run `agent-browser get text "#tuner-status"` and `agent-browser get text "#record-status"`. Both return `未开始`.
- **Clean load.** Run `agent-browser errors` and `agent-browser console`. Neither shows an error. Run `agent-browser --json network requests`. No request has a status >= 400.
- **Proof.** Run `agent-browser screenshot "$VERIFY_EVIDENCE/home.png"`, then `view_image.py "$VERIFY_EVIDENCE/home.png" "页面标题、标题下方的状态文字、调音器的状态和按钮分别是什么？逐字引用。"`.

## Gotchas

- `ok` only proves `/api/health`. It does not prove the tuner WebSocket. `stack.sh doctor` checks that separately.
- Opening the page does not trigger the microphone permission prompt. The prompt first appears on 开始调音器 or 开始录音. With the fake-mic config the prompt never appears at all, because Chrome auto-grants (see Stand-in gaps in `SKILL.md`).
- The dev server on 5173 serves source files, not the build. The capture worklet then loads through a Vite dev URL that the 4173 build never uses. A pass on 4173 says nothing about 5173.
