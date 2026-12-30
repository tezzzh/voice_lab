import wave
from datetime import datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import pitch, recordings
from app.main import app
from tests import signals

SR = recordings.SAMPLE_RATE


@pytest.fixture(autouse=True)
def recordings_dir(tmp_path, monkeypatch):
    folder = tmp_path / "recordings"
    monkeypatch.setenv("RECORDINGS_DIR", str(folder))
    return folder


def pcm16(audio: np.ndarray) -> bytes:
    return (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()


def upload(body: bytes, sample_rate: int = SR):
    return TestClient(app).post(f"/api/recordings?sampleRate={sample_rate}", content=body)


def test_upload_saves_48k_mono_16bit_wav(recordings_dir):
    response = upload(pcm16(signals.pure(440, seconds=3)))
    assert response.status_code == 200
    body = response.json()
    assert body["seconds"] == 3.0
    assert recordings.NAME_PATTERN.match(body["name"])
    path = recordings_dir / body["name"]
    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, SR)
        assert wav.getnframes() == 3 * SR
        samples = np.frombuffer(wav.readframes(wav.getnframes()), "<i2") / 32768
    assert pitch.nearest_note(pitch.detect_pitch_hz(samples[:4800], SR))[0] == 69


def test_saved_file_is_served_back(recordings_dir):
    body = upload(pcm16(signals.pure(440, seconds=1))).json()
    response = TestClient(app).get(body["url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == (recordings_dir / body["name"]).read_bytes()


def test_name_clash_gets_a_suffix():
    when = datetime(2026, 12, 31, 1, 2, 3)
    pcm = pcm16(signals.pure(440, seconds=1))
    first, _ = recordings.save(pcm, SR, now=when)
    second, _ = recordings.save(pcm, SR, now=when)
    assert first.name == "20261231-010203.wav"
    assert second.name == "20261231-010203-2.wav"


def test_exactly_two_minutes_is_accepted():
    response = upload(bytes(recordings.MAX_SECONDS * SR * 2))
    assert response.status_code == 200
    assert response.json()["seconds"] == 120.0


def test_over_two_minutes_is_rejected(recordings_dir):
    response = upload(bytes((recordings.MAX_SECONDS * SR + 1) * 2))
    assert response.status_code == 400
    assert "120" in response.json()["detail"]
    assert not recordings_dir.exists() or not any(recordings_dir.iterdir())


def test_over_16_mb_is_rejected_without_saving(recordings_dir):
    response = upload(bytes(recordings.MAX_UPLOAD_BYTES + 2))
    assert response.status_code == 413
    assert not recordings_dir.exists() or not any(recordings_dir.iterdir())


@pytest.mark.parametrize(
    ("body", "rate", "status"),
    [
        (bytes(SR * 2), 44100, 400),  # wrong sample rate
        (bytes(SR * 2 + 1), SR, 400),  # odd byte count
        (bytes(SR // 4 * 2), SR, 400),  # 0.25 s, too short
        (b"", SR, 400),
    ],
)
def test_bad_uploads_are_rejected(body, rate, status):
    assert upload(body, rate).status_code == status


def test_missing_sample_rate_is_rejected():
    assert TestClient(app).post("/api/recordings", content=bytes(SR * 2)).status_code == 422


@pytest.mark.parametrize(
    "name", ["../pyproject.toml", "..%2Fpyproject.toml", "x.wav", "20261231-010203.txt"]
)
def test_only_generated_names_can_be_fetched(name):
    assert TestClient(app).get(f"/api/recordings/{name}").status_code == 404
