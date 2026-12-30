"""Pitch detection and note naming for the tuner.

Detection uses Praat's autocorrelation method through parselmouth. The search range (60-2500 Hz)
is wider than the supported range (E2-C6) on purpose: a tone outside E2-C6 is then reported at its
real frequency and rejected as out of range, instead of being folded into a wrong octave.
"""

import math

import numpy as np
import parselmouth

A4_HZ = 440.0
A4_MIDI = 69
LOWEST_MIDI = 40  # E2, 82.41 Hz
HIGHEST_MIDI = 84  # C6, 1046.50 Hz

PITCH_FLOOR_HZ = 60.0
# Praat needs three periods of the floor frequency. A 50 ms chunk on its own needs a floor of
# at least 60 Hz plus margin; 75 Hz still sits below E2 (82.41 Hz).
CHUNK_PITCH_FLOOR_HZ = 75.0
PITCH_CEILING_HZ = 2500.0
TIME_STEP_S = 0.01
# At least this share of analysis frames must be voiced, otherwise the chunk counts as silence.
MIN_VOICED_SHARE = 0.5

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def midi_to_hz(midi: int) -> float:
    return A4_HZ * 2 ** ((midi - A4_MIDI) / 12)


def hz_to_midi_float(hz: float) -> float:
    return A4_MIDI + 12 * math.log2(hz / A4_HZ)


def note_name(midi: int) -> str:
    """Note name with octave number, for example 69 -> "A4" and 40 -> "E2"."""
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def in_supported_range(midi: int) -> bool:
    return LOWEST_MIDI <= midi <= HIGHEST_MIDI


def nearest_note(hz: float) -> tuple[int, float]:
    """Return the nearest MIDI note and the deviation from it in cents (-50 to +50)."""
    exact = hz_to_midi_float(hz)
    midi = round(exact)
    return midi, (exact - midi) * 100


def min_samples_for_floor(floor_hz: float, sample_rate: int) -> int:
    return int(3.2 * sample_rate / floor_hz)


def detect_pitch_hz(
    samples: np.ndarray, sample_rate: int, pitch_floor: float = PITCH_FLOOR_HZ
) -> float | None:
    """Median F0 of a mono float signal in [-1, 1], or None when it is unvoiced or too short."""
    if samples.size < min_samples_for_floor(pitch_floor, sample_rate):
        return None
    sound = parselmouth.Sound(samples.astype(np.float64), sampling_frequency=sample_rate)
    pitch = sound.to_pitch_ac(
        time_step=TIME_STEP_S,
        pitch_floor=pitch_floor,
        pitch_ceiling=PITCH_CEILING_HZ,
    )
    frequencies = pitch.selected_array["frequency"]
    if frequencies.size == 0:
        return None
    voiced = frequencies[frequencies > 0]
    if voiced.size < MIN_VOICED_SHARE * frequencies.size:
        return None
    return float(np.median(voiced))
