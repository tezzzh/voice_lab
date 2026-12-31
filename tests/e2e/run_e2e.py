"""End-to-end check: real backend + built frontend + real Chrome via agent-browser.

Run from the repo root (scripts/verify.sh does this). Exit 0 when every check passes,
1 when a check fails, 3 when the servers or the browser cannot start.
`--fast` skips the 2-minute recording; every skipped check is printed as [SKIP].
Each feature's checks live in its own check_*.py module.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time

import check_keyboard
import check_recorder
import check_tuner
from browser import (
    ARTIFACTS,
    ROOT,
    ab,
    check,
    failures,
    info,
    js,
    metrics,
    screenshot,
    skipped,
    text,
)

BACKEND_PORT = 8710
FRONTEND_PORT = 4173
URL = f"http://127.0.0.1:{FRONTEND_PORT}/"


def wait_for_port(port: int, timeout: float = 20) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.2)
    return False


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


# Long tasks are entries over 50 ms by definition, so any entry is a failure.
LOAD_PERF_JS = """(async () => {
  const longTasks = await new Promise((resolve) => {
    const seen = [];
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) seen.push(Math.round(e.duration));
    }).observe({ type: "longtask", buffered: true });
    setTimeout(() => resolve(seen), 500);
  });
  return {
    heapMB: +(performance.memory.usedJSHeapSize / 1048576).toFixed(1),
    longTasksMs: longTasks,
  };
})()"""


def page_checks() -> None:
    print("page:")
    loaded = "document.querySelector('#backend-status').textContent !== '检查中'"
    waited = ab("wait", "--fn", loaded, "--timeout", "10000")
    check(bool(waited.get("success")), "page finished loading", str(waited.get("error") or ""))
    status = text("#backend-status")
    check(status == "ok", "#backend-status shows backend health", f"text={status!r}")

    perf = js(LOAD_PERF_JS) or {}
    info("JS heap used at load MB", perf.get("heapMB"))
    long_tasks = perf.get("longTasksMs")
    check(long_tasks == [], "no long tasks over 50 ms during load", f"longTasksMs={long_tasks}")
    screenshot("home.png")


def browser_health_checks() -> None:
    print("browser health (whole run):")
    messages = ab("console").get("data", {}).get("messages", [])
    console_errors = [m["text"] for m in messages if m.get("type") == "error"]
    check(not console_errors, "no console errors", "; ".join(console_errors))

    page_errors = [e["text"] for e in ab("errors").get("data", {}).get("errors", [])]
    check(not page_errors, "no uncaught page errors", "; ".join(page_errors))

    requests = ab("network", "requests").get("data", {}).get("requests", [])
    bad = [f"{r['status']} {r['url']}" for r in requests if r.get("status", 0) >= 400]
    check(not bad, "no failed network requests", "; ".join(bad))


def run_checks(fast: bool) -> None:
    opened = ab("open", URL)
    if not opened.get("success"):
        print(f"browser failed to open {URL}: {opened.get('error')}")
        sys.exit(3)
    page_checks()
    check_tuner.run()
    check_keyboard.run()
    check_recorder.run(fast=fast)
    browser_health_checks()


def main() -> int:
    fast = "--fast" in sys.argv[1:]
    unknown = [a for a in sys.argv[1:] if a != "--fast"]
    if unknown:
        print(f"unknown arguments: {unknown}; only --fast is supported")
        return 2
    for port in (BACKEND_PORT, FRONTEND_PORT):
        if port_in_use(port):
            print(f"port {port} is already in use; stop that process first")
            return 3

    # The backend writes recordings to a throwaway folder, never to the user's recordings/.
    recordings_tmp = tempfile.TemporaryDirectory(prefix="voice-e2e-recordings-")
    os.environ["RECORDINGS_DIR"] = recordings_tmp.name
    servers = [
        subprocess.Popen(
            ["uv", "run", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
            cwd=ROOT / "backend",
            env=os.environ.copy(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ),
        subprocess.Popen(
            ["npx", "vite", "preview", "--port", str(FRONTEND_PORT), "--strictPort"],
            cwd=ROOT / "frontend",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ),
    ]
    try:
        for port in (BACKEND_PORT, FRONTEND_PORT):
            if not wait_for_port(port):
                print(f"server on port {port} did not start")
                return 3
        run_checks(fast)
    finally:
        ab("close")
        for server in servers:
            server.terminate()
        for server in servers:
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
        recordings_tmp.cleanup()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    report = {"mode": "fast" if fast else "full", "skipped": skipped, **metrics}
    (ARTIFACTS / "e2e_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    mode = "fast" if fast else "full"
    if failures:
        print(f"E2E FAILED ({mode}): {', '.join(failures)}")
        return 1
    print(f"E2E PASSED ({mode}, {len(skipped)} skipped)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
