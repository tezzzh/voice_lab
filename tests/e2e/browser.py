"""Thin helpers around the agent-browser CLI, plus the pass/fail bookkeeping for E2E checks."""

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "verify"
SESSION = f"verify-{os.getpid()}"

passed: list[str] = []
failures: list[str] = []
skipped: list[str] = []
metrics: dict[str, object] = {}


def check(ok: bool, label: str, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f": {detail}" if detail else ""))
    if ok:
        passed.append(label)
    else:
        failures.append(label)
        failure_screenshot(label)


def skip(label: str, reason: str) -> None:
    """A check that was not run. Printed so a fast run is never mistaken for a full one."""
    skipped.append(label)
    print(f"  [SKIP] {label}: {reason}")


def info(label: str, value: object) -> None:
    metrics[label] = value
    print(f"  [INFO] {label} = {value}")


def ab(*args: str, timeout: float = 60) -> dict:
    """Run one agent-browser command and return its JSON envelope."""
    env = {
        **os.environ,
        "AGENT_BROWSER_CONFIG": str(ROOT / "config" / "agent-browser.json"),
        "AGENT_BROWSER_SESSION": SESSION,
    }
    try:
        proc = subprocess.run(
            ["agent-browser", "--json", *args],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"agent-browser {args[0]} timed out after {timeout}s"}
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return {"success": False, "error": (proc.stderr or proc.stdout).strip()}


def js(expression: str, timeout: float = 60):
    """Evaluate JavaScript in the page and return its result (None on failure)."""
    reply = ab("eval", expression, timeout=timeout)
    if not reply.get("success"):
        print(f"  [WARN] eval failed: {reply.get('error')}")
        return None
    return reply.get("data", {}).get("result")


def text(selector: str) -> str | None:
    return ab("get", "text", selector).get("data", {}).get("text")


def wait_js(condition: str, timeout_ms: int = 10000) -> dict:
    # The CLI call must outlive the browser-side wait, or it is killed before the wait ends.
    return ab(
        "wait", "--fn", condition, "--timeout", str(timeout_ms), timeout=timeout_ms / 1000 + 30
    )


def start_long_task_log(name: str) -> None:
    """Record every long task (>50 ms by definition) from now on into window[name]."""
    js(
        f"""(() => {{
  window.{name} = [];
  new PerformanceObserver((list) => {{
    for (const e of list.getEntries()) window.{name}.push(Math.round(e.duration));
  }}).observe({{ type: "longtask" }});
  return true;
}})()"""
    )


def _capture(name: str) -> tuple[Path, bool]:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS / name
    path.unlink(missing_ok=True)
    taken = ab("screenshot", str(path))
    return path, bool(taken.get("success")) and path.exists()


def screenshot(name: str) -> Path:
    path, ok = _capture(name)
    check(ok, f"screenshot {name} saved", str(path))
    return path


def failure_screenshot(label: str) -> None:
    """Capture the page the moment a check fails, as artifacts/verify/fail-<check>.png.

    Not a check itself, so it does not change the pass/fail counts.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:60] or "check"
    name = f"fail-{slug}.png"
    n = 2
    while (ARTIFACTS / name).exists():
        name = f"fail-{slug}-{n}.png"
        n += 1
    path, ok = _capture(name)
    print(f"  [SHOT] {path if ok else 'failure screenshot not saved: ' + name}")
