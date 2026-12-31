import asyncio
import time
import wave
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import acoustics, feedback, gemini
from app.main import app

SR = 48000
RNG = np.random.default_rng(7)


def voice(hz: float = 220, seconds: float = 2, noise: float = 0.0) -> np.ndarray:
    """Harmonic tone like a sung vowel, plus white noise to imitate breathiness."""
    t = np.arange(int(SR * seconds)) / SR
    x = sum((1 / n) * np.sin(2 * np.pi * hz * n * t) for n in range(1, 20) if hz * n < SR / 2)
    x = 0.5 * x / np.max(np.abs(x))
    return x + noise * RNG.standard_normal(t.size)


def write_wav(path: Path, audio: np.ndarray) -> Path:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        wav.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return path


# ---- library measures ----


def test_clean_tone_has_high_hnr_and_no_breathiness(tmp_path):
    result = acoustics.analyse_file(write_wav(tmp_path / "a.wav", voice(noise=0.002)))
    assert result.hnr_db is not None and result.hnr_db > acoustics.BREATHY_SLIGHT_BELOW_DB
    assert result.breathiness == acoustics.BREATHY_NONE
    assert result.voiced_seconds > 1.5


def test_noisy_tone_has_low_hnr_and_is_breathy(tmp_path):
    result = acoustics.analyse_file(write_wav(tmp_path / "a.wav", voice(noise=0.15)))
    assert result.hnr_db is not None and result.hnr_db < acoustics.BREATHY_CLEAR_BELOW_DB
    assert result.breathiness == acoustics.BREATHY_CLEAR


def test_more_noise_means_lower_hnr(tmp_path):
    values = [
        acoustics.analyse_file(write_wav(tmp_path / f"{n}.wav", voice(noise=n))).hnr_db
        for n in (0.005, 0.03, 0.1)
    ]
    assert values[0] > values[1] > values[2]


def test_brighter_tone_has_less_negative_slope(tmp_path):
    t = np.arange(SR * 2) / SR
    dark = 0.4 * np.sin(2 * np.pi * 220 * t)
    bright = voice(noise=0.0)
    s_dark = acoustics.analyse_file(write_wav(tmp_path / "d.wav", dark)).spectral_slope_db
    s_bright = acoustics.analyse_file(write_wav(tmp_path / "b.wav", bright)).spectral_slope_db
    assert s_dark is not None and s_bright is not None
    assert s_bright > s_dark


def test_silence_gives_no_numbers_and_no_nan(tmp_path):
    result = acoustics.analyse_file(write_wav(tmp_path / "s.wav", np.zeros(SR * 2)))
    assert result.hnr_db is None
    assert result.spectral_slope_db is None
    assert result.breathiness is None


@pytest.mark.parametrize(
    ("hnr", "level"),
    [(None, None), (5.0, "明显"), (11.9, "明显"), (12.0, "轻微"), (17.9, "轻微"), (18.0, "没有")],
)
def test_breathiness_bands(hnr, level):
    assert acoustics.breathiness_from_hnr(hnr) == level


# ---- cross-check ----


def library(level: str | None, hnr: float | None = 20.0) -> acoustics.LibraryResult:
    return acoustics.LibraryResult(hnr, -15.0, 2.0, level)


def model(level: str) -> dict:
    return {"breathiness": level}


@pytest.mark.parametrize(
    ("lib_level", "model_level", "expected"),
    [
        ("没有", "没有", "没有"),
        ("轻微", "明显", "轻微"),  # same direction: both hear some breathiness
        ("明显", "轻微", "明显"),
        ("没有", "轻微", "不确定"),
        ("明显", "没有", "不确定"),
    ],
)
def test_cross_check_marks_opposite_directions_uncertain(lib_level, model_level, expected):
    assert feedback.cross_check(library(lib_level), model(model_level))["breathiness"] == expected


def test_cross_check_without_model_or_library():
    assert feedback.cross_check(library("没有"), None)["breathiness"] is None
    assert feedback.cross_check(library(None, hnr=None), model("没有"))["breathiness"] is None


# ---- build: model failures never hide the library numbers ----


class RecordingJudge:
    """Fake judge that records what each step received."""

    def __init__(self, level: str = "没有"):
        self.level = level
        self.judge_args: tuple = ()
        self.explain_args: tuple = ()

    def judge(self, audio_path):
        self.judge_args = (audio_path,)
        return gemini.Judgement("平稳", "良好", self.level, "真声", "没有", simulated=True)

    def explain(self, judgement, library):
        self.explain_args = (judgement, library)
        return "解释"


class FailingJudge:
    def __init__(self, error: Exception):
        self.error = error

    def judge(self, audio_path):
        raise self.error

    def explain(self, judgement, library):
        raise AssertionError("explain must not run when judge failed")


class SlowJudge:
    def judge(self, audio_path):
        time.sleep(1.0)
        return gemini.Judgement("平稳", "良好", "没有", "真声", "没有", simulated=True)

    def explain(self, judgement, library):
        return ""


@pytest.fixture
def clip(tmp_path) -> Path:
    return write_wav(tmp_path / "20261231-010203.wav", voice(noise=0.002))


def test_first_model_call_gets_only_the_audio(clip):
    judge = RecordingJudge()
    result = asyncio.run(feedback.build(clip, judge))
    assert judge.judge_args == (clip,)
    # Step 2 is the only one that sees the numbers, and it sees the same numbers as the page.
    assert judge.explain_args[1].as_dict() == result["library"]
    assert result["model"]["explanation"] == "解释"
    assert result["modelError"] is None


def test_disagreement_reaches_the_page(clip):
    result = asyncio.run(feedback.build(clip, RecordingJudge(level="明显")))
    assert result["library"]["breathiness"] == "没有"
    assert result["crossCheck"]["breathiness"] == "不确定"


@pytest.mark.parametrize(
    ("judge", "message"),
    [
        (None, "没有可用的 Gemini 客户端"),
        (gemini.OffJudge(), "没有启用 Gemini（GEMINI_PROVIDER=off）"),
        (FailingJudge(gemini.GeminiUnavailable("没有 API key")), "没有 API key"),
        (FailingJudge(RuntimeError("boom")), "Gemini 出错：RuntimeError"),
    ],
)
def test_model_failure_keeps_library_numbers(clip, judge, message):
    result = asyncio.run(feedback.build(clip, judge))
    assert result["library"]["hnrDb"] is not None
    assert result["library"]["spectralSlopeDb"] is not None
    assert result["model"] is None
    assert result["modelError"] == message
    assert result["crossCheck"]["breathiness"] is None


def test_model_timeout_keeps_library_numbers(clip):
    result = asyncio.run(feedback.build(clip, SlowJudge(), timeout_s=0.2))
    assert result["model"] is None
    assert result["modelError"] == "Gemini 超过 0.2 秒没有返回"
    assert result["library"]["hnrDb"] is not None


def test_mock_judge_is_marked_simulated(clip):
    result = asyncio.run(feedback.build(clip, gemini.MockJudge()))
    assert result["model"]["simulated"] is True
    assert "模拟" in result["model"]["explanation"]


def test_judgement_rejects_unknown_levels():
    with pytest.raises(ValueError):
        gemini.Judgement("", "", "很多", "真声", "", simulated=False)
    with pytest.raises(ValueError):
        gemini.Judgement("", "", "没有", "头声", "", simulated=False)


# ---- HTTP ----


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDINGS_DIR", str(tmp_path))
    pcm = (voice(noise=0.002) * 32767).astype("<i2").tobytes()
    client = TestClient(app)
    return client, client.post(f"/api/recordings?sampleRate={SR}", content=pcm).json()["name"]


def test_feedback_endpoint_uses_mock_by_default(saved, monkeypatch):
    monkeypatch.delenv("GEMINI_PROVIDER", raising=False)
    client, name = saved
    body = client.post(f"/api/recordings/{name}/feedback").json()
    assert body["recording"] == name
    assert body["library"]["breathiness"] == "没有"
    assert body["model"]["simulated"] is True
    assert body["crossCheck"]["breathiness"] == "没有"


def test_feedback_endpoint_reports_unknown_provider(saved, monkeypatch):
    monkeypatch.setenv("GEMINI_PROVIDER", "nonsense")
    client, name = saved
    body = client.post(f"/api/recordings/{name}/feedback").json()
    assert body["model"] is None
    assert "nonsense" in body["modelError"]
    assert body["library"]["hnrDb"] is not None


def test_feedback_for_missing_recording_is_404(saved):
    client, _ = saved
    assert client.post("/api/recordings/20200101-000000.wav/feedback").status_code == 404
