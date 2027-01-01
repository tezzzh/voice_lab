"""End-to-end check: real backend + built frontend + real Chrome via agent-browser.

Run from the repo root (scripts/verify.sh does this). Exit 0 when every check passes,
1 when a check fails, 3 when the servers or the browser cannot start.
`--fast` skips the 2-minute recording; every skipped check is printed as [SKIP].
Each feature's checks live in its own check_*.py module.
Ports: backend 8710 and vite preview 4173 by default; override with VOICE_LAB_BACKEND_PORT and
VOICE_LAB_FRONTEND_PORT. An invalid value exits with 2 before anything starts.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from collections import Counter

import check_keyboard
import check_recorder
import check_tuner
import checklist
from browser import (
    ARTIFACTS,
    ROOT,
    ab,
    check,
    failures,
    info,
    js,
    metrics,
    passed,
    screenshot,
    skipped,
    text,
)


def port_from_env(name: str, default: int) -> int:
    """Read a TCP port from the environment. Unset or empty means the default.

    Only plain decimal 1-65535 without leading zeros is accepted (no "0x10", no "010"), the same
    rule as frontend/vite.config.ts and .pi/skills/verify-voice/scripts/stack.sh.
    """
    raw = os.environ.get(name, "")
    if raw == "":
        return default
    if not (raw.isascii() and raw.isdigit() and raw[0] != "0" and int(raw) <= 65535):
        print(f"{name}={raw!r} is not a valid port (decimal 1-65535)", file=sys.stderr)
        sys.exit(2)
    return int(raw)


BACKEND_PORT = port_from_env("VOICE_LAB_BACKEND_PORT", 8710)
FRONTEND_PORT = port_from_env("VOICE_LAB_FRONTEND_PORT", 4173)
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
    load_avg = machine_load_avg()
    info("load longTasksMs (1st load)", long_tasks)
    info("machine load average at 1st load (1/5/15 min)", load_avg)
    detail = f"longTasksMs={long_tasks}, loadavg={load_avg}"
    if long_tasks != []:
        # A long task on a busy machine can be scheduler jitter. Measure once more on a fresh
        # page load. The 50 ms rule is unchanged: the check passes only if that load has no
        # long task, and the detail shows both measurements and the load average of each.
        retry_tasks = remeasure_load_long_tasks(loaded)
        retry_avg = machine_load_avg()
        info("load longTasksMs (retest, fresh load)", retry_tasks)
        info("machine load average at retest (1/5/15 min)", retry_avg)
        detail = (
            f"1st longTasksMs={long_tasks} (loadavg={load_avg}); "
            f"retest on fresh load longTasksMs={retry_tasks} (loadavg={retry_avg})"
        )
        long_tasks = retry_tasks
    check(long_tasks == [], "no long tasks over 50 ms during load", detail)
    screenshot("home.png", full=True)


def machine_load_avg() -> list[float] | None:
    """1/5/15-minute load average of this machine, or None where the OS has none."""
    try:
        return [round(x, 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        return None


def remeasure_load_long_tasks(loaded: str):
    """Open the page again from scratch and return its load long tasks (None if it failed)."""
    blank = ab("open", "about:blank")
    opened = ab("open", URL) if blank.get("success") else blank
    if not opened.get("success"):
        print(f"  [WARN] retest: could not reopen {URL}: {opened.get('error')}")
        return None
    waited = ab("wait", "--fn", loaded, "--timeout", "10000")
    if not waited.get("success"):
        print(f"  [WARN] retest: page did not finish loading: {waited.get('error')}")
        return None
    return (js(LOAD_PERF_JS) or {}).get("longTasksMs")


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


COUNTS = ARTIFACTS / "e2e_counts.json"


def write_counts(mode: str) -> list[str]:
    """Write e2e_counts.json for verify.sh. Returns problems with the checklist, if any.

    expected comes from checklist.py. passed only counts listed checks, so passed == expected
    means every listed check ran and passed. skipped counts listed checks that never ran
    (for example after the browser failed to start).
    """
    want = checklist.labels(mode)
    ran = Counter(passed) + Counter(failures)
    counts = {
        "mode": mode,
        "expected": checklist.expected(mode),
        "passed": sum((Counter(passed) & want).values()),
        "failed": len(failures),
        "skipped": sum((want - ran).values()),
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    tmp = COUNTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(counts, indent=2) + "\n")
    tmp.replace(COUNTS)
    print(f"E2E counts ({mode}): {counts}")
    problems = [f"not in checklist.py: {k}" for k in (ran - want)]
    if not failures:
        problems += [f"listed but did not run: {k}" for k in (want - ran)]
    return problems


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
    mode = "fast" if fast else "full"
    COUNTS.unlink(missing_ok=True)
    try:
        code = run_e2e(fast)
    except SystemExit as stop:
        code = stop.code if isinstance(stop.code, int) else 1
    # Counts are written on every path, including early exits, so verify.sh never has to
    # guess them from the terminal output.
    problems = write_counts(mode)
    if code == 0 and problems:
        print("E2E checklist mismatch (update tests/e2e/checklist.py):")
        for problem in problems:
            print(f"  {problem}")
        return 1
    return code


def run_e2e(fast: bool) -> int:
    mode = "fast" if fast else "full"
    for port in (BACKEND_PORT, FRONTEND_PORT):
        if port_in_use(port):
            print(f"port {port} is already in use; stop that process first")
            return 3

    # The backend writes recordings to a throwaway folder, never to the user's recordings/.
    recordings_tmp = tempfile.TemporaryDirectory(prefix="voice-e2e-recordings-")
    os.environ["RECORDINGS_DIR"] = recordings_tmp.name
    # vite.config.ts reads these for the preview port and the /api proxy target.
    os.environ["VOICE_LAB_BACKEND_PORT"] = str(BACKEND_PORT)
    os.environ["VOICE_LAB_FRONTEND_PORT"] = str(FRONTEND_PORT)
    servers = [
        subprocess.Popen(
            ["uv", "run", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
            cwd=ROOT / "backend",
            env=os.environ.copy(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ),
        subprocess.Popen(
            # Bind IPv4 explicitly: URL and wait_for_port use 127.0.0.1, and Node may resolve
            # vite's default "localhost" to ::1 only.
            [
                "npx",
                "vite",
                "preview",
                "--host",
                "127.0.0.1",
                "--port",
                str(FRONTEND_PORT),
                "--strictPort",
            ],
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
    report = {"mode": mode, "skipped": skipped, **metrics}
    (ARTIFACTS / "e2e_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    if failures:
        print(f"E2E FAILED ({mode}): {', '.join(failures)}")
        return 1
    print(f"E2E PASSED ({mode}, {len(skipped)} skipped)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
