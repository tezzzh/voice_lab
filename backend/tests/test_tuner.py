import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import tuner
from app.main import app
from app.pitch import midi_to_hz
from tests import signals

CHUNK = int(signals.SR * 0.05)  # 50 ms, the browser's send interval


def chunks(audio: np.ndarray):
    for start in range(0, audio.size - CHUNK + 1, CHUNK):
        yield audio[start : start + CHUNK]


def feed(audio: np.ndarray) -> list[dict]:
    session = tuner.TunerSession(sample_rate=signals.SR)
    return [session.process_chunk(c) for c in chunks(audio)]


def test_steady_a4_becomes_stable_after_three_agreeing_chunks():
    results = feed(signals.pure(440, seconds=0.5))
    statuses = [r["status"] for r in results]
    # Chunk 1 fills half the window. Chunks 2-3 are voiced but not yet agreed on.
    assert statuses[:3] == [tuner.SILENT, tuner.UNSTABLE, tuner.UNSTABLE]
    assert statuses[3:] == [tuner.STABLE] * (len(results) - 3)
    assert results[-1]["note"] == "A4"
    assert results[-1]["cents"] == 0


def test_jumping_between_notes_is_unstable():
    session = tuner.TunerSession(sample_rate=signals.SR)
    results = []
    for i in range(10):
        hz = midi_to_hz(60 if i % 2 else 67)  # C4 and G4, alternating every 50 ms
        results.append(session.process_chunk(signals.pure(hz, seconds=0.05)))
    assert all(r["status"] != tuner.STABLE for r in results)


def test_silence_and_noise_never_name_a_note():
    for audio in (signals.silence(0.5), signals.white_noise(0.5)):
        assert all("note" not in r for r in feed(audio))
        assert {r["status"] for r in feed(audio)} == {tuner.SILENT}


@pytest.mark.parametrize("hz", [60.0, 1500.0])
def test_out_of_range_never_names_a_note(hz):
    results = feed(signals.pure(hz, seconds=0.5))
    assert all("note" not in r for r in results)
    assert results[-1]["status"] == tuner.OUT_OF_RANGE


@pytest.mark.parametrize("midi", [40, 84])
def test_both_ends_of_range_become_stable(midi):
    results = feed(signals.weak_fundamental(midi_to_hz(midi), seconds=0.5))
    assert results[-1]["status"] == tuner.STABLE
    assert results[-1]["note"] == {40: "E2", 84: "C6"}[midi]


def test_websocket_streams_a4_in_50ms_chunks():
    client = TestClient(app)
    with client.websocket_connect("/api/tuner") as ws:
        ws.send_json({"sampleRate": signals.SR})
        replies = []
        for chunk in chunks(signals.pure(440, seconds=0.5)):
            ws.send_bytes(chunk.astype("<f4").tobytes())
            replies.append(ws.receive_json())
    assert len(replies) == 10
    assert replies[-1]["status"] == tuner.STABLE
    assert replies[-1]["note"] == "A4"
    assert all(r["serverMs"] < 50 for r in replies)


def test_websocket_rejects_bad_sample_rate():
    client = TestClient(app)
    with client.websocket_connect("/api/tuner") as ws:
        ws.send_json({"sampleRate": 12345})
        message = ws.receive()
    assert message["type"] == "websocket.close"
    assert message["code"] == 1003


def test_websocket_rejects_oversized_chunk():
    client = TestClient(app)
    with client.websocket_connect("/api/tuner") as ws:
        ws.send_json({"sampleRate": signals.SR})
        ws.send_bytes(np.zeros(signals.SR * 2, dtype="<f4").tobytes())
        message = ws.receive()
    assert message["type"] == "websocket.close"
    assert message["code"] == 1009
