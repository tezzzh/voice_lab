"""HTTP and WebSocket entry point for the voice practice demo."""

import time

import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from app import feedback, gemini, keyboard, recordings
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


@app.post("/api/recordings")
async def upload_recording(request: Request, sampleRate: int) -> dict:  # noqa: N803 (query name)
    """Body: raw 16-bit little-endian mono PCM. Reads at most MAX_UPLOAD_BYTES + 1 bytes."""
    declared = request.headers.get("content-length")
    if declared is not None and int(declared) > recordings.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "录音超过 16 MB")
    body = bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body) > recordings.MAX_UPLOAD_BYTES:
            raise HTTPException(413, "录音超过 16 MB")
    try:
        path, seconds = recordings.save(bytes(body), sampleRate)
    except recordings.RecordingError as error:
        raise HTTPException(400, str(error)) from error
    return {"name": path.name, "seconds": round(seconds, 2), "url": f"/api/recordings/{path.name}"}


@app.get("/api/recordings/{name}")
def get_recording(name: str) -> FileResponse:
    path = recordings.find(name)
    if path is None:
        raise HTTPException(404, "没有这个录音")
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/recordings/{name}/feedback")
async def recording_feedback(name: str) -> dict:
    path = recordings.find(name)
    if path is None:
        raise HTTPException(404, "没有这个录音")
    try:
        judge = gemini.judge_from_env()
    except gemini.GeminiUnavailable as error:
        return await feedback.build(path, None, unavailable_reason=str(error))
    return await feedback.build(path, judge)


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
