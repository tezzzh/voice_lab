"""Piano keyboard E2E: layout, mouse play, computer-key play, and Z/X octave shift."""

import json

from browser import ab, check, info, js, screenshot, text, wait_js

LAYOUT = """JSON.stringify((() => {
  const keys = [...document.querySelectorAll('#piano .key')];
  const box = document.querySelector('#piano').getBoundingClientRect();
  const whites = keys.filter((k) => k.classList.contains('white'));
  const rects = whites.map((k) => k.getBoundingClientRect());
  const overflow = rects.some((r) => r.left < box.left - 1 || r.right > box.right + 1);
  const gaps = rects.slice(1).map((r, i) => Math.round(r.left - rects[i].right));
  return {
    total: keys.length,
    white: whites.length,
    black: keys.length - whites.length,
    first: keys[0].dataset.note,
    last: keys[keys.length - 1].dataset.note,
    whiteWidthPx: Math.round(rects[0].width),
    overflow,
    maxGapPx: Math.max(...gaps.map(Math.abs)),
  };
})())"""


def label_of(note: str) -> str | None:
    return js(f"document.querySelector('#piano [data-note=\"{note}\"] .computer-key').textContent")


def played() -> list[str]:
    return js("window.__voice.playedNotes") or []


def press(key: str) -> None:
    ab("press", key)


def run() -> None:
    print("keyboard:")
    ready = wait_js("document.querySelector('#piano').dataset.ready === 'true'", 10000)
    check(bool(ready.get("success")), "keyboard drawn", str(ready.get("error") or ""))

    layout = json.loads(js(LAYOUT) or "{}")
    check(
        (layout.get("total"), layout.get("white"), layout.get("black")) == (45, 27, 18),
        "45 keys: 27 white, 18 black",
        f"{layout.get('total')} / {layout.get('white')} / {layout.get('black')}",
    )
    check(
        (layout.get("first"), layout.get("last")) == ("E2", "C6"),
        "range E2-C6",
        f"{layout.get('first')}-{layout.get('last')}",
    )
    check(layout.get("overflow") is False, "all white keys fit inside the panel")
    check(layout.get("maxGapPx", 99) <= 1, "white keys touch without gaps", str(layout))
    info("white key width px", layout.get("whiteWidthPx"))

    label = text("#keyboard-octave")
    check(label == "电脑键盘：C3–C5（Z 降八度，X 升八度）", "default octave C3-C5", f"{label!r}")
    check(label_of("C3") == "C" and label_of("C5") == "I", "C3 labelled C, C5 labelled I")
    screenshot("keyboard_default.png", focus="#keyboard")

    ab("click", '#piano [data-note="A4"]')
    hz = js("window.__voice.lastOscillatorHz")
    check(played()[-1:] == ["A4"], "mouse click on A4 plays A4", f"played={played()}")
    check(hz == 440, "A4 oscillator at 440 Hz", f"hz={hz}")

    # Computer keys at the default position: C -> C3, Q -> C4, I -> C5.
    for key, note in (("c", "C3"), ("q", "C4"), ("i", "C5"), ("f", "C#3")):
        press(key)
        check(played()[-1:] == [note], f"key {key.upper()} plays {note}", f"played={played()[-1:]}")

    # X shifts up: C -> C4, I -> C6 (top of range). Another X is a no-op.
    press("x")
    label = text("#keyboard-octave")
    check(label == "电脑键盘：C4–C6（Z 降八度，X 升八度）", "X shifts to C4-C6", f"{label!r}")
    press("i")
    check(played()[-1:] == ["C6"], "after X, key I plays C6", f"played={played()[-1:]}")
    press("x")
    check(text("#keyboard-octave") == label, "X at the top does nothing")

    # Z twice: lowest position. B -> E2 (bottom of range), C is unmapped below E2.
    press("z")
    press("z")
    label = text("#keyboard-octave")
    check(label == "电脑键盘：E2–C4（Z 降八度，X 升八度）", "Z Z shifts to E2-C4", f"{label!r}")
    before = len(played())
    press("c")
    check(len(played()) == before, "key C below E2 plays nothing", f"played={played()[-1:]}")
    press("b")
    check(played()[-1:] == ["E2"], "key B plays E2", f"played={played()[-1:]}")
    screenshot("keyboard_low.png", focus="#keyboard")

    down = js("document.querySelectorAll('#piano .key.down').length")
    check(down == 0, "no key left pressed after key-up", f"down={down}")
