"""Piano keyboard layout and the computer-keyboard mapping, served to the page as one table.

The page only draws what this returns and looks keys up in `key_maps`. All note math is here.

Computer keyboard: two octaves in the classic tracker layout, plus one extra C on top.
- Lower octave: white keys on the bottom row (C V B N M , .), black keys on the home row
  above them (F G  J K L). Z and X are not notes: they shift the octave.
- Upper octave: white keys on the Q row (Q W E R T Y U, then I for the next C), black keys on
  the number row (2 3  5 6 7).
"""

from app.pitch import HIGHEST_MIDI, LOWEST_MIDI, in_supported_range, midi_to_hz, note_name

BLACK_PITCH_CLASSES = {1, 3, 6, 8, 10}

# Computer key -> semitones above the lower octave's C.
KEY_OFFSETS: dict[str, int] = {
    # lower octave
    "c": 0, "f": 1, "v": 2, "g": 3, "b": 4, "n": 5, "j": 6,
    "m": 7, "k": 8, ",": 9, "l": 10, ".": 11,
    # upper octave
    "q": 12, "2": 13, "w": 14, "3": 15, "e": 16, "r": 17, "5": 18,
    "t": 19, "6": 20, "y": 21, "7": 22, "u": 23,
    "i": 24,
}  # fmt: skip

OCTAVE_DOWN_KEY = "z"
OCTAVE_UP_KEY = "x"

# The lower octave's C can be C2, C3 or C4. C2 reaches below E2 and C4 reaches C6 at the top,
# so these three positions cover E2-C6 and no other position adds a playable note.
OCTAVE_BASES = (36, 48, 60)
DEFAULT_BASE = 48  # C3: plays C3-C5, the middle of most voices


def is_black(midi: int) -> bool:
    return midi % 12 in BLACK_PITCH_CLASSES


def piano_keys() -> list[dict]:
    keys = []
    white_index = -1
    for midi in range(LOWEST_MIDI, HIGHEST_MIDI + 1):
        black = is_black(midi)
        if not black:
            white_index += 1
        keys.append(
            {
                "midi": midi,
                "name": note_name(midi),
                "hz": round(midi_to_hz(midi), 3),
                "black": black,
                # A black key sits on the boundary to the right of this white key.
                "whiteIndex": white_index,
            }
        )
    return keys


def key_map(base: int) -> dict[str, int]:
    """Computer key -> MIDI note for one octave position. Keys outside E2-C6 are left out."""
    return {
        key: base + offset
        for key, offset in KEY_OFFSETS.items()
        if in_supported_range(base + offset)
    }


def layout() -> dict:
    return {
        "keys": piano_keys(),
        "bases": list(OCTAVE_BASES),
        "defaultBase": DEFAULT_BASE,
        "baseNames": {str(b): note_name(b) for b in OCTAVE_BASES},
        "keyMaps": {str(b): key_map(b) for b in OCTAVE_BASES},
        "octaveDownKey": OCTAVE_DOWN_KEY,
        "octaveUpKey": OCTAVE_UP_KEY,
    }
