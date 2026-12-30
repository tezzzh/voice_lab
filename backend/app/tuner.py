"""Per-connection tuner state: rolling audio buffer plus a stability rule.

The browser sends one chunk about every 50 ms. Each chunk is analysed together with the audio
before it, so the analysis window is always ANALYSIS_WINDOW_S long. That keeps several periods
of E2 (12 ms per period) inside the window.

A chunk "agrees" on a note only when the window and the newest chunk on its own both name it.
The second check matters because two different notes inside one window can share a lower common
fundamental (C4 + G4 reads as C3), and the overlapping windows would then all agree on a note
nobody sang.

A note name is shown only after STABLE_FRAMES consecutive chunks agree on the same note.
Anything else shows as "不确定" in the page.
"""

from dataclasses import dataclass, field

import numpy as np

from app import pitch

ANALYSIS_WINDOW_S = 0.1
STABLE_FRAMES = 3

# Values of the "status" field sent to the browser.
SILENT = "silent"  # no voiced sound in the window
UNSTABLE = "unstable"  # a note was heard but recent chunks disagree
OUT_OF_RANGE = "out_of_range"  # voiced, but outside E2-C6
STABLE = "stable"  # the same in-range note for STABLE_FRAMES chunks


@dataclass
class TunerSession:
    sample_rate: int
    _buffer: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    _recent_midi: list[int | None] = field(default_factory=list)

    def process_chunk(self, chunk: np.ndarray) -> dict:
        window_len = int(self.sample_rate * ANALYSIS_WINDOW_S)
        self._buffer = np.concatenate([self._buffer, chunk.astype(np.float32)])[-window_len:]
        if self._buffer.size < window_len:
            return self._remember(None, {"status": SILENT})

        hz = pitch.detect_pitch_hz(self._buffer, self.sample_rate)
        if hz is None:
            return self._remember(None, {"status": SILENT})

        midi, cents = pitch.nearest_note(hz)
        result = {"hz": round(hz, 1)}
        if not pitch.in_supported_range(midi):
            return self._remember(None, {**result, "status": OUT_OF_RANGE})

        chunk_hz = pitch.detect_pitch_hz(chunk, self.sample_rate, pitch.CHUNK_PITCH_FLOOR_HZ)
        chunk_agrees = chunk_hz is not None and pitch.nearest_note(chunk_hz)[0] == midi
        self._remember(midi if chunk_agrees else None, result)
        if self._recent_midi == [midi] * STABLE_FRAMES:
            return {
                **result,
                "status": STABLE,
                "note": pitch.note_name(midi),
                "cents": round(cents),
            }
        return {**result, "status": UNSTABLE}

    def _remember(self, midi: int | None, result: dict) -> dict:
        self._recent_midi = (self._recent_midi + [midi])[-STABLE_FRAMES:]
        return result
