import pytest
from fastapi.testclient import TestClient

from app import keyboard
from app.main import app
from app.pitch import HIGHEST_MIDI, LOWEST_MIDI, midi_to_hz


def test_45_keys_27_white_18_black_from_e2_to_c6():
    keys = keyboard.piano_keys()
    assert len(keys) == 45
    assert sum(not k["black"] for k in keys) == 27
    assert sum(k["black"] for k in keys) == 18
    assert keys[0]["name"] == "E2" and keys[-1]["name"] == "C6"
    assert [k["midi"] for k in keys] == list(range(LOWEST_MIDI, HIGHEST_MIDI + 1))


def test_key_frequencies_and_names():
    by_name = {k["name"]: k for k in keyboard.piano_keys()}
    assert by_name["A4"]["hz"] == 440.0
    assert by_name["E2"]["hz"] == pytest.approx(82.407, abs=0.001)
    assert by_name["C6"]["hz"] == pytest.approx(1046.502, abs=0.001)
    assert by_name["C#4"]["black"] and not by_name["C4"]["black"]
    for k in keyboard.piano_keys():
        assert k["hz"] == pytest.approx(midi_to_hz(k["midi"]), abs=0.001)


def test_white_index_counts_white_keys_left_to_right():
    keys = keyboard.piano_keys()
    whites = [k["whiteIndex"] for k in keys if not k["black"]]
    assert whites == list(range(27))
    # A black key shares the index of the white key on its left.
    for left, key in zip(keys, keys[1:], strict=False):
        if key["black"]:
            assert key["whiteIndex"] == left["whiteIndex"]


def test_computer_keys_cover_two_octaves_plus_top_c():
    offsets = sorted(keyboard.KEY_OFFSETS.values())
    assert offsets == list(range(25))
    assert len(set(keyboard.KEY_OFFSETS)) == 25


def test_octave_keys_are_not_notes():
    assert keyboard.OCTAVE_DOWN_KEY not in keyboard.KEY_OFFSETS
    assert keyboard.OCTAVE_UP_KEY not in keyboard.KEY_OFFSETS


def test_black_note_keys_sit_on_the_upper_row():
    lower_blacks = set("fgjkl")
    upper_blacks = set("23567")
    for key, offset in keyboard.KEY_OFFSETS.items():
        black = keyboard.is_black(48 + offset)
        assert black == (key in lower_blacks | upper_blacks), key


def test_default_position_plays_c3_to_c5():
    mapping = keyboard.key_map(keyboard.DEFAULT_BASE)
    assert mapping["c"] == 48 and mapping["q"] == 60 and mapping["i"] == 72
    assert len(mapping) == 25


def test_low_position_drops_notes_below_e2():
    mapping = keyboard.key_map(36)
    assert "c" not in mapping and "f" not in mapping and "v" not in mapping and "g" not in mapping
    assert mapping["b"] == 40  # E2
    assert len(mapping) == 21


def test_high_position_reaches_c6():
    mapping = keyboard.key_map(60)
    assert mapping["i"] == 84  # C6
    assert len(mapping) == 25


def test_three_positions_reach_every_key():
    reachable = set()
    for base in keyboard.OCTAVE_BASES:
        reachable |= set(keyboard.key_map(base).values())
    assert reachable == set(range(LOWEST_MIDI, HIGHEST_MIDI + 1))


def test_layout_endpoint():
    body = TestClient(app).get("/api/keyboard").json()
    assert len(body["keys"]) == 45
    assert body["defaultBase"] == 48
    assert body["baseNames"] == {"36": "C2", "48": "C3", "60": "C4"}
    assert body["keyMaps"]["48"]["q"] == 60
    assert body["octaveDownKey"] == "z" and body["octaveUpKey"] == "x"
