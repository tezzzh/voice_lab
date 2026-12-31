"""Whole-clip voice measures from the professional library (Praat via parselmouth).

- HNR (harmonics-to-noise ratio, dB): mean over voiced frames. Breathy voice adds noise,
  so lower HNR means more breathiness.
- Spectral slope (dB): mean energy in 1-4 kHz minus mean energy in 0-1 kHz (Praat Ltas
  "Get slope"). More negative means less high-frequency energy, a darker or softer tone.
  Shown as a reference for register only; no judgement is made from it.

The breathiness bands below are starting values, not yet checked against real recordings.
They are listed as pending in docs/design.md.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import parselmouth
from parselmouth.praat import call

HNR_TIME_STEP_S = 0.01
HNR_MIN_PITCH_HZ = 75.0  # below E2 (82.4 Hz)
LTAS_BANDWIDTH_HZ = 100.0
SLOPE_LOW_BAND_HZ = (0.0, 1000.0)
SLOPE_HIGH_BAND_HZ = (1000.0, 4000.0)
# A clip with less voiced time than this gives no stable HNR.
MIN_VOICED_SECONDS = 0.3

BREATHY_CLEAR_BELOW_DB = 12.0  # HNR under this: clearly breathy
BREATHY_SLIGHT_BELOW_DB = 18.0  # HNR under this: slightly breathy

# Breathiness levels shared by the library and Gemini.
BREATHY_NONE = "没有"
BREATHY_SLIGHT = "轻微"
BREATHY_CLEAR = "明显"
BREATHY_LEVELS = (BREATHY_NONE, BREATHY_SLIGHT, BREATHY_CLEAR)


@dataclass(frozen=True)
class LibraryResult:
    hnr_db: float | None  # None when the clip has too little voiced sound
    spectral_slope_db: float | None
    voiced_seconds: float
    breathiness: str | None  # one of BREATHY_LEVELS, or None when HNR is missing

    def as_dict(self) -> dict:
        return {
            "hnrDb": self.hnr_db,
            "spectralSlopeDb": self.spectral_slope_db,
            "voicedSeconds": self.voiced_seconds,
            "breathiness": self.breathiness,
        }


def breathiness_from_hnr(hnr_db: float | None) -> str | None:
    if hnr_db is None:
        return None
    if hnr_db < BREATHY_CLEAR_BELOW_DB:
        return BREATHY_CLEAR
    if hnr_db < BREATHY_SLIGHT_BELOW_DB:
        return BREATHY_SLIGHT
    return BREATHY_NONE


def _finite_or_none(value: float, digits: int = 1) -> float | None:
    return round(value, digits) if value is not None and math.isfinite(value) else None


def analyse_sound(sound: parselmouth.Sound) -> LibraryResult:
    harmonicity = sound.to_harmonicity_cc(
        time_step=HNR_TIME_STEP_S,
        minimum_pitch=HNR_MIN_PITCH_HZ,
        silence_threshold=0.1,
        periods_per_window=1.0,
    )
    frames = harmonicity.values[0]
    voiced_seconds = round(float(np.sum(frames != -200)) * HNR_TIME_STEP_S, 2)
    hnr = None
    if voiced_seconds >= MIN_VOICED_SECONDS:
        hnr = _finite_or_none(call(harmonicity, "Get mean", 0, 0))

    slope = None
    if voiced_seconds >= MIN_VOICED_SECONDS:
        ltas = call(sound, "To Ltas", LTAS_BANDWIDTH_HZ)
        slope = _finite_or_none(
            call(ltas, "Get slope", *SLOPE_LOW_BAND_HZ, *SLOPE_HIGH_BAND_HZ, "energy")
        )
    return LibraryResult(hnr, slope, voiced_seconds, breathiness_from_hnr(hnr))


def analyse_file(path: Path) -> LibraryResult:
    return analyse_sound(parselmouth.Sound(str(path)))
