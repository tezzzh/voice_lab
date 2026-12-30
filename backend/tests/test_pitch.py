import json
import time
from pathlib import Path

import numpy as np
import pytest

from app import pitch
from tests import signals

ALL_NOTES = list(range(pitch.LOWEST_MIDI, pitch.HIGHEST_MIDI + 1))
REPORT = Path(__file__).resolve().parents[2] / "artifacts" / "verify" / "tuner_accuracy.json"
# Synthetic tones sit exactly on the note, so the reading must be very close to 0 cents.
MAX_CENTS_ERROR = 5


def test_range_is_e2_to_c6_with_45_notes():
    assert len(ALL_NOTES) == 45
    assert pitch.note_name(ALL_NOTES[0]) == "E2"
    assert pitch.note_name(ALL_NOTES[-1]) == "C6"
    assert round(pitch.midi_to_hz(ALL_NOTES[0]), 2) == 82.41
    assert round(pitch.midi_to_hz(ALL_NOTES[-1]), 2) == 1046.50


@pytest.mark.parametrize(
    ("midi", "name"), [(40, "E2"), (48, "C3"), (57, "A3"), (60, "C4"), (69, "A4"), (81, "A5")]
)
def test_note_name_includes_octave(midi, name):
    assert pitch.note_name(midi) == name


def test_octave_accuracy_all_45_notes_and_3_timbres():
    """Every note, every timbre: octave must be right and cents within MAX_CENTS_ERROR."""
    wrong = []
    worst_cents = 0.0
    timings_ms = []
    pitch.detect_pitch_hz(signals.pure(440), signals.SR)  # warm up before timing
    for midi in ALL_NOTES:
        hz = pitch.midi_to_hz(midi)
        for kind, make in signals.KINDS.items():
            started = time.perf_counter()
            detected = pitch.detect_pitch_hz(make(hz), signals.SR)
            timings_ms.append((time.perf_counter() - started) * 1000)
            if detected is None:
                wrong.append((pitch.note_name(midi), kind, None))
                continue
            got_midi, cents = pitch.nearest_note(detected)
            worst_cents = max(worst_cents, abs(cents))
            if got_midi != midi or abs(cents) > MAX_CENTS_ERROR:
                wrong.append((pitch.note_name(midi), kind, round(detected, 1)))

    total = len(ALL_NOTES) * len(signals.KINDS)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps(
            {
                "cases": total,
                "correct": total - len(wrong),
                "wrong": wrong,
                "worst_abs_cents": round(worst_cents, 2),
                "detect_ms_p50": round(float(np.percentile(timings_ms, 50)), 2),
                "detect_ms_p95": round(float(np.percentile(timings_ms, 95)), 2),
                "detect_ms_max": round(max(timings_ms), 2),
                "window_s": 0.1,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    assert wrong == [], f"{len(wrong)}/{total} wrong: {wrong}"


@pytest.mark.parametrize("offset_cents", [-30, -10, 10, 30])
def test_detuned_note_reports_cents(offset_cents):
    hz = pitch.midi_to_hz(69) * 2 ** (offset_cents / 1200)
    midi, cents = pitch.nearest_note(pitch.detect_pitch_hz(signals.pure(hz), signals.SR))
    assert midi == 69
    assert abs(cents - offset_cents) <= 2


@pytest.mark.parametrize("make", [signals.silence, signals.white_noise])
def test_silence_and_noise_have_no_pitch(make):
    assert pitch.detect_pitch_hz(make(), signals.SR) is None


def test_below_detection_floor_has_no_pitch():
    assert pitch.detect_pitch_hz(signals.pure(40), signals.SR) is None


@pytest.mark.parametrize("hz", [60.0, 73.4, 1174.7, 1500.0, 2000.0])
def test_outside_e2_c6_is_detected_at_real_frequency_and_rejected(hz):
    """Out-of-range tones must not fold into a wrong in-range octave."""
    detected = pitch.detect_pitch_hz(signals.pure(hz), signals.SR)
    assert detected == pytest.approx(hz, rel=0.01)
    midi, _ = pitch.nearest_note(detected)
    assert not pitch.in_supported_range(midi)
