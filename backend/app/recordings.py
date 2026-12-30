"""Saving and serving practice recordings.

The browser uploads the whole clip after stop as raw 16-bit little-endian mono PCM, with the
sample rate in the query string. This module checks the limits and writes a standard WAV file
to RECORDINGS_DIR as <YYYYMMDD-HHMMSS>.wav (with -2, -3 ... on a name clash).
"""

import os
import re
import wave
from datetime import datetime
from pathlib import Path

SAMPLE_RATE = 48000
SAMPLE_WIDTH_BYTES = 2
MAX_SECONDS = 120
MAX_UPLOAD_BYTES = 16 * 1024 * 1024
# Anything shorter is almost certainly an accidental click on stop.
MIN_SECONDS = 0.5

NAME_PATTERN = re.compile(r"^\d{8}-\d{6}(-\d+)?\.wav$")
DEFAULT_DIR = Path(__file__).resolve().parents[2] / "recordings"


class RecordingError(ValueError):
    """The upload breaks a limit. The message is shown to the user."""


def recordings_dir() -> Path:
    return Path(os.environ.get("RECORDINGS_DIR", DEFAULT_DIR))


def validate(pcm: bytes, sample_rate: int) -> float:
    """Return the duration in seconds, or raise RecordingError."""
    if sample_rate != SAMPLE_RATE:
        raise RecordingError(f"采样率必须是 {SAMPLE_RATE} Hz，收到 {sample_rate}")
    if len(pcm) > MAX_UPLOAD_BYTES:
        raise RecordingError("录音超过 16 MB")
    if len(pcm) % SAMPLE_WIDTH_BYTES:
        raise RecordingError("录音数据长度不对")
    seconds = len(pcm) / SAMPLE_WIDTH_BYTES / sample_rate
    if seconds > MAX_SECONDS:
        raise RecordingError(f"录音超过 {MAX_SECONDS} 秒")
    if seconds < MIN_SECONDS:
        raise RecordingError("录音太短")
    return seconds


def save(pcm: bytes, sample_rate: int, now: datetime | None = None) -> tuple[Path, float]:
    seconds = validate(pcm, sample_rate)
    folder = recordings_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stem = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    path = folder / f"{stem}.wav"
    suffix = 2
    while path.exists():
        path = folder / f"{stem}-{suffix}.wav"
        suffix += 1
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(SAMPLE_WIDTH_BYTES)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return path, seconds


def find(name: str) -> Path | None:
    """Path of a saved recording, or None. Only plain generated names are accepted."""
    if not NAME_PATTERN.match(name):
        return None
    path = recordings_dir() / name
    return path if path.is_file() else None
