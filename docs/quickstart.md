# 本地运行与验证

## 前提

- macOS 或 Linux，桌面版 Chrome 或 Edge
- Python 3.12（`backend/pyproject.toml` 要求 `>=3.12,<3.13`）和 [uv](https://docs.astral.sh/uv/)
- Node 20.19 及以上和 npm
- 运行验证还需要 `jq`（`scripts/verify.sh` 用它写结果文件）和 `agent-browser`

## 端口

| 端口 | 谁在用 | 来源 |
|---|---|---|
| 8710 | 后端 uvicorn（`/api/*`，含调音器 WebSocket `/api/tuner`） | `frontend/vite.config.ts`、`tests/e2e/run_e2e.py` |
| 5173 | 前端开发服务器 `npm run dev`（`strictPort`） | `frontend/vite.config.ts` |
| 4173 | `vite preview`，只在 E2E 里用 | `frontend/vite.config.ts`、`tests/e2e/run_e2e.py` |

前端在 5173 和 4173 上都把 `/api` 代理到后端（默认 `http://127.0.0.1:8710`）。

后端和 preview 端口默认 8710 / 4173，可以用环境变量 `VOICE_LAB_BACKEND_PORT`、`VOICE_LAB_FRONTEND_PORT` 覆盖（`frontend/vite.config.ts`、`tests/e2e/run_e2e.py`、`.pi/skills/verify-voice/scripts/stack.sh` 都读这两个变量；不是合法端口号时报错退出）。tez-loop 并行跑多个任务时，用它给每个任务分配自己的一组端口。开发服务器 5173 不变。

## 启动后端

```bash
cd backend
uv sync
uv run uvicorn app.main:app --port 8710
```

可选环境变量：

- `RECORDINGS_DIR`：录音保存目录，默认是仓库根目录的 `recordings/`。
- `GEMINI_PROVIDER`：默认 `mock`，反馈里的模型结果是模拟数据。

## 启动前端

另开一个终端：

```bash
cd frontend
npm install
npm run dev
```

打开 http://127.0.0.1:5173/ ，浏览器询问麦克风权限时选允许。

## 运行完整验证

第一次运行前安装浏览器驱动，并装好前端依赖：

```bash
npm i -g agent-browser
agent-browser install          # 下载 agent-browser 自带的 Chrome
(cd frontend && npm install)
```

在仓库根目录运行：

```bash
./scripts/verify.sh            # 完整模式，约 2.5 分钟，含一次真实的 2 分钟录音
./scripts/verify.sh --fast     # 约 25 秒，只跳过 2 分钟录音的检查，不能代替完整模式
```

`verify.sh` 依次运行 5 步，任一步失败就停止：

1. `ruff check` 和 `ruff format --check`（`backend/`、`tests/e2e/`）
2. `pytest`（`backend/`）
3. `tsc --noEmit`（`frontend/`）
4. `vite build`（`frontend/`）
5. E2E：启动后端（8710）和 `vite preview`（4173），用 agent-browser 驱动 Chrome，麦克风由 `tests/fixtures/a4_440hz.wav` 代替（参数在 `config/agent-browser.json`）

注意：

- 要用的两个端口（默认 8710 和 4173，见上）必须空着。E2E 启动前发现端口被占用会返回退出码 3。按上面的方式手动启动的后端也占 8710，跑验证前先停掉它。
- E2E 的录音写进临时目录，跑完删除，不会写进 `recordings/`。
- 想用本机安装的 Chrome，设置 `AGENT_BROWSER_EXECUTABLE_PATH`。

退出码：0 通过，1 有检查失败，2 参数错误，3 服务或浏览器没能启动。

成功时最后输出 `verify.sh: all steps passed (full)`。结果写在 `artifacts/verify/`：`verify_result.json`（每次运行都会写，含 `exit_code` 和 E2E 计数）、`pytest.xml`、`e2e_metrics.json` 和截图。性能阈值见 `docs/design.md`。
