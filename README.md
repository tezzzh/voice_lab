# voice_lab · 练声

在本机运行的练声小工具，有四个功能：调音器、钢琴键盘、练声录音和练声反馈。前端很薄，用 Vite 和 TypeScript 写成。音高检测、录音保存和声学分析都在 Python 后端完成，用的是 FastAPI 和 [parselmouth](https://github.com/YannickJadoul/Parselmouth)（Praat）。

这个仓库也是一次实验：用 [pi](https://github.com/badlogic/pi-mono) 加上 poteto 的 [pstack](https://github.com/cursor/plugins/tree/main/pstack) 思路，让 agent 自己写代码、自己验证。所有验证都通过 `./scripts/verify.sh` 运行：它用 [agent-browser](https://github.com/vercel-labs/agent-browser) 驱动真实的 Chrome，用一个 440 Hz 的 WAV 文件代替麦克风，然后检查页面上的文字、截图和性能数据。

![整页](docs/images/overview.png)

## 功能

### 调音器

点"开始调音器"后，页面每 50 ms 通过 WebSocket 把一段麦克风音频发给后端，由 parselmouth 测出音高。页面显示带八度编号的音名、Hz 和偏差音分。偏差在 ±10 音分以内显示"准"，超出则显示"偏高"或"偏低"。音高不稳定或超出 E2–C6 时显示"不确定"。

![调音器显示 A4、440.0 Hz、0 音分、准](docs/images/tuner.png)

### 钢琴键盘

键盘从 E2 到 C6，共 45 个键（27 个白键、18 个黑键）。鼠标可以点任意一个键。电脑键盘默认弹 C3–C5，按 Z 降一个八度，按 X 升一个八度。键上的蓝色字母是对应的电脑按键。

![钢琴键盘，A4 按下](docs/images/keyboard.png)

### 练声录音

录音最长 2 分钟，停止后自动保存为 `recordings/<时间>.wav`（48 kHz、单声道、16 位），保存后可以马上回放。浏览器的自动增益、降噪和回声消除都已关闭，所以录音时请戴耳机。

![录音已保存，播放器 0:03](docs/images/recorder.png)

### 练声反馈

录音保存后自动开始分析，结果分三栏显示：

- 专业库数值：parselmouth 算出的谐噪比（HNR）和频谱斜率。
- Gemini 判断：气息、闭合、漏气、声区、挤嗓子。现在还没有接入 Gemini，这一栏是模拟数据，每项都标了"（模拟）"。
- 分歧：两边对漏气的判断方向不一致时，标为"不确定"。

![三栏反馈](docs/images/feedback.png)

上面的截图都由 agent-browser 拍摄，麦克风输入是 `tests/fixtures/a4_440hz.wav`。纯正弦波的 HNR 有 90 多 dB，真人声音通常在 5–30 dB 之间。

## 运行

需要：macOS 或 Linux，桌面版 Chrome 或 Edge，Python 3.12 和 [uv](https://docs.astral.sh/uv/)，Node 20.19 及以上。

```bash
# 后端，端口 8710
cd backend
uv sync
uv run uvicorn app.main:app --port 8710

# 前端，端口 5173（另开一个终端）
cd frontend
npm install
npm run dev
```

然后打开 http://127.0.0.1:5173/ 。浏览器会询问麦克风权限，选允许。

如果调音器一直显示"没有检测到声音"，先在 `chrome://settings/content/microphone` 里确认选中的是你正在用的麦克风，不是虚拟设备。

## 验证

```bash
npm i -g agent-browser     # 浏览器驱动
agent-browser install      # 下载 agent-browser 自带的 Chrome

./scripts/verify.sh --fast # 约 25 秒，跳过 2 分钟录音
./scripts/verify.sh        # 约 2.5 分钟，完整模式
```

`verify.sh` 依次运行 ruff、pytest、`tsc --noEmit`、`vite build` 和 E2E，有一步失败就退出，返回非零退出码。E2E 会启动后端和 `vite preview`，端口默认 8710/4173，可用环境变量 `VOICE_LAB_BACKEND_PORT`、`VOICE_LAB_FRONTEND_PORT` 覆盖，`vite preview` 的 `/api` 代理也跟着变；用到的两个端口要空着。例如 `VOICE_LAB_BACKEND_PORT=8720 VOICE_LAB_FRONTEND_PORT=4183 ./scripts/verify.sh`。端口值必须是 1-65535 的十进制整数，否则直接报错退出。开发服务器（`npm run dev`）仍固定在 5173。E2E 检查的内容：

- 45 个音的八度准确率（pytest，合成信号）
- 调音器延迟 p95 < 100 ms
- 录满 2 分钟后 JS 堆内存增长 < 20 MB
- 音频丢帧为 0
- 没有超过 50 ms 的长任务
- 没有 console 错误，也没有失败的网络请求

E2E 的录音写进临时目录，跑完自动删除，不会写进 `recordings/`。如果想用本机安装的 Chrome，设置 `AGENT_BROWSER_EXECUTABLE_PATH`。

## 目录

| 路径 | 内容 |
|---|---|
| `backend/app/` | 音高检测（`pitch.py`、`tuner.py`）、键盘布局（`keyboard.py`）、录音（`recordings.py`）、声学分析和反馈（`acoustics.py`、`feedback.py`、`gemini.py`） |
| `backend/tests/` | pytest |
| `frontend/src/` | 页面、麦克风采集（AudioWorklet）、Web Audio 发声 |
| `tests/e2e/` | agent-browser E2E，每个功能一个 `check_*.py` |
| `scripts/verify.sh` | 唯一的验证入口 |
| `config/agent-browser.json` | fake mic 等 Chrome 启动参数 |
| `docs/design.md` | 设计文档 |
| `.pi/skills/` | pi 的项目 skill，`verify-voice` 是手动驱动页面和取证的说明 |
| `AGENTS.md` | 给 agent 的 skill 索引和两条硬规则 |

## 还没做或还没验证

- 没有接入真实的 Gemini，需要 API key。
- 调音器和 HNR 只用合成信号测过，没测过真人的假声和气声。
- 漏气的 HNR 分档（低于 12 dB 为"明显"，12–18 dB 为"轻微"）是起步值，还没有用真人录音校准。
- 自动测试用的是 fake mic，真实麦克风和耳机这条路径没有自动测试覆盖。

## 许可

`.pi/skills/create-verification-skill/` 和 `.pi/skills/maintain-verification-skill/` 移植自 [pstack](https://github.com/cursor/plugins/tree/main/pstack)，许可证是 MIT，见各自目录下的 `LICENSE`。
