# Piano keyboard

The user sees a piano from E2 to C6: 45 keys, 27 white and 18 black. Clicking a key plays it. Computer keys play two octaves plus the next C. Z shifts the computer keys down an octave and X shifts them up. The keys currently mapped show their letters in blue, and a hint above the piano names the playable range.

## Sub-features

- `kb-layout`: 45 keys, 27 white and 18 black, E2 to C6, white keys touching with no gaps, everything inside the panel.
- `kb-mouse`: a mouse click plays that key at its exact frequency (A4 = 440 Hz).
- `kb-computer`: the default position plays C3–C5. Bottom row C V B N M , . for white keys, F G J K L for black keys, Q–U then I for the upper octave, 2 3 5 6 7 for its black keys.
- `kb-octave`: there are three positions. Z Z gives E2–C4 (C2 base, keys below E2 do nothing), the default gives C3–C5, and X gives C4–C6. Pressing beyond the end does nothing.
- `kb-release`: no key stays highlighted after key-up or pointer-up.

## How to get to it (user POV)

- Mouse: click any key in the 钢琴键盘 panel.
- Computer keyboard: press letter keys anywhere on the page while focus is not in a text field.
- Octave: Z and X.

## Driving it with agent-browser

Preconditions:

- Baseline from the index, freshly opened page (default position C3–C5).
- Run `agent-browser wait --fn "document.querySelector('#piano').dataset.ready === 'true'" --timeout 10000`. It returns `true`.

- **Layout.** Run `agent-browser eval "JSON.stringify({total:document.querySelectorAll('#piano .key').length,white:document.querySelectorAll('#piano .key.white').length,first:document.querySelector('#piano .key').dataset.note,last:[...document.querySelectorAll('#piano .key')].pop().dataset.note})"`. It returns `{"total":45,"white":27,"first":"E2","last":"C6"}`.
- **Range hint.** Run `agent-browser get text "#keyboard-octave"`. It returns `电脑键盘：C3–C5（Z 降八度，X 升八度）`.
- **Mouse.** Run `agent-browser click '#piano [data-note="A4"]'`, then `agent-browser eval "JSON.stringify([window.__voice.playedNotes.at(-1), window.__voice.lastOscillatorHz])"`. It returns `["A4",440]`.
- **Computer keys.** Run `agent-browser press c`, `press q`, `press i` and `press f`, reading `window.__voice.playedNotes.at(-1)` after each. Expect `C3`, `C4`, `C5` and `C#3`.
- **Octave up.** Run `agent-browser press x`, then `get text "#keyboard-octave"`, which returns `电脑键盘：C4–C6（Z 降八度，X 升八度）`. Then `press i` plays `C6`. Another `press x` leaves the hint unchanged.
- **Octave down to the bottom.** Run `press z` twice. The hint reads `电脑键盘：E2–C4（Z 降八度，X 升八度）`. Then `press c` adds nothing to `playedNotes` (C2 is below E2), and `press b` plays `E2`.
- **Release.** Run `agent-browser eval "document.querySelectorAll('#piano .key.down').length"`. It returns `0`.
- **Proof.** Run `agent-browser snapshot -i > "$VERIFY_EVIDENCE/kb-layout.aria.txt"` and take `agent-browser screenshot "$VERIFY_EVIDENCE/keyboard_default.png"` on a fresh page after scrolling `#keyboard` into view and `keyboard_low.png` after Z Z. Ask `view_image.py` to name the far left and far right white keys, the 2-and-3 grouping of the black keys, the hint text, and the first and last lettered keys.

## Gotchas

- Sound output is not observed. `lastOscillatorHz` is the oscillator frequency the page set. Nobody listens to the speaker.
- `agent-browser press` sends key-down and key-up together, so it cannot prove a held note. To test holding, use `keydown` and `keyup` separately.
- Key letters are lowercase in `data` and uppercase on screen. `,` and `.` are keys too.
- The design doc once said 26 white and 19 black keys. That was wrong. E2–C6 has 27 white and 18 black keys.
