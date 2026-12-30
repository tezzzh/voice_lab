"""HTTP and WebSocket entry point for the voice practice demo."""

import time

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app import keyboard
from app.tuner import TunerSession

app = FastAPI(title="voice-practice")

ALLOWED_SAMPLE_RATES = {16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000}
# A chunk is about 50 ms. Anything over one second of audio is a client bug or abuse.
MAX_CHUNK_SECONDS = 1.0


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/keyboard")
def keyboard_layout() -> dict:
    return keyboard.layout()


@app.websocket("/api/tuner")
async def tuner(websocket: WebSocket) -> None:
    """Protocol: first a JSON text message {"sampleRate": N}, then binary float32 mono chunks.

    Every chunk gets exactly one JSON reply, in order, so the client can pair replies with sends.
    """
    await websocket.accept()
    try:
        config = await websocket.receive_json()
        sample_rate = config.get("sampleRate") if isinstance(config, dict) else None
        if sample_rate not in ALLOWED_SAMPLE_RATES:
            await websocket.close(code=1003, reason="unsupported sampleRate")
            return

        session = TunerSession(sample_rate=sample_rate)
        max_bytes = int(sample_rate * MAX_CHUNK_SECONDS) * 4
        while True:
            data = await websocket.receive_bytes()
            if len(data) == 0 or len(data) % 4 or len(data) > max_bytes:
                await websocket.close(code=1009, reason="bad chunk size")
                return
            started = time.perf_counter()
            result = session.process_chunk(np.frombuffer(data, dtype="<f4"))
            result["serverMs"] = round((time.perf_counter() - started) * 1000, 2)
            await websocket.send_json(result)
    except WebSocketDisconnect:
        return
