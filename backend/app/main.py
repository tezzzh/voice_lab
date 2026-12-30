"""HTTP and WebSocket entry point for the voice practice demo."""

from fastapi import FastAPI

app = FastAPI(title="voice-practice")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
