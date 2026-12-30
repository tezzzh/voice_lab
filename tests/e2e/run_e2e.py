"""End-to-end check: real backend + built frontend + real Chrome via agent-browser.

Run from the repo root (scripts/verify.sh does this). Exit 0 when every check passes,
1 when a check fails, 3 when the servers or the browser cannot start.
"""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "verify"
BACKEND_PORT = 8710
FRONTEND_PORT = 4173
URL = f"http://127.0.0.1:{FRONTEND_PORT}/"
SESSION = f"verify-{os.getpid()}"

failures: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f": {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def ab(*args: str) -> dict:
    """Run one agent-browser command and return its JSON envelope."""
    env = {
        **os.environ,
        "AGENT_BROWSER_CONFIG": str(ROOT / "config" / "agent-browser.json"),
        "AGENT_BROWSER_SESSION": SESSION,
    }
    proc = subprocess.run(
        ["agent-browser", "--json", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return {"success": False, "error": (proc.stderr or proc.stdout).strip()}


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


def run_checks() -> None:
    opened = ab("open", URL)
    if not opened.get("success"):
        print(f"browser failed to open {URL}: {opened.get('error')}")
        sys.exit(3)

    loaded = "document.querySelector('#backend-status').textContent !== '检查中'"
    waited = ab("wait", "--fn", loaded)
    check(bool(waited.get("success")), "page finished loading", str(waited.get("error") or ""))

    text = ab("get", "text", "#backend-status").get("data", {}).get("text")
    check(text == "ok", "#backend-status shows backend health", f"text={text!r}")

    messages = ab("console").get("data", {}).get("messages", [])
    console_errors = [m["text"] for m in messages if m.get("type") == "error"]
    check(not console_errors, "no console errors", "; ".join(console_errors))

    page_errors = [e["text"] for e in ab("errors").get("data", {}).get("errors", [])]
    check(not page_errors, "no uncaught page errors", "; ".join(page_errors))

    requests = ab("network", "requests").get("data", {}).get("requests", [])
    bad = [f"{r['status']} {r['url']}" for r in requests if r.get("status", 0) >= 400]
    check(not bad, "no failed network requests", "; ".join(bad))

    perf = ab("eval", PERF_JS).get("data", {}).get("result") or {}
    heap_mb = perf.get("heapMB")
    long_tasks = perf.get("longTasksMs")
    print(f"  [INFO] JS heap used = {heap_mb} MB")
    check(long_tasks == [], "no long tasks over 50 ms during load", f"longTasksMs={long_tasks}")

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    shot = ARTIFACTS / "home.png"
    taken = ab("screenshot", str(shot))
    check(bool(taken.get("success")) and shot.exists(), "screenshot saved", str(shot))


# Long tasks are entries over 50 ms by definition, so any entry is a failure.
PERF_JS = """(async () => {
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


def main() -> int:
    for port in (BACKEND_PORT, FRONTEND_PORT):
        if port_in_use(port):
            print(f"port {port} is already in use; stop that process first")
            return 3

    servers = [
        subprocess.Popen(
            ["uv", "run", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
            cwd=ROOT / "backend",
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
        run_checks()
    finally:
        ab("close")
        for server in servers:
            server.terminate()
        for server in servers:
            server.wait(timeout=10)

    if failures:
        print(f"E2E FAILED: {', '.join(failures)}")
        return 1
    print("E2E PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
