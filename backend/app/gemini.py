"""Voice-quality judgement by a multimodal model, behind one small interface.

Two calls, in this order (docs/design.md, "专业库和 Gemini 互相校准"):
1. judge(audio): the model hears the clip only. It never sees the library numbers here,
   otherwise it tends to repeat them and the cross-check means nothing.
2. explain(judgement, library): only after step 1, the model gets the numbers and says where
   and why the two disagree.

Only a mock exists for now. The real Gemini client is added once there is an API key; it must
implement the same two methods. GEMINI_PROVIDER picks the client:
- "mock" (default): fixed answers, clearly labelled as simulated in the page.
- "off": no model; the page shows the library numbers and says why the model column is empty.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.acoustics import BREATHY_LEVELS, BREATHY_NONE, LibraryResult

REGISTERS = ("真声", "混声", "假声")


class GeminiUnavailable(Exception):
    """The model column cannot be filled. The message is shown to the user."""


@dataclass(frozen=True)
class Judgement:
    breath: str  # 气息
    closure: str  # 闭合
    breathiness: str  # 漏气, one of acoustics.BREATHY_LEVELS
    register: str  # 声区, one of REGISTERS
    strain: str  # 挤嗓子
    simulated: bool

    def __post_init__(self) -> None:
        if self.breathiness not in BREATHY_LEVELS:
            raise ValueError(f"breathiness must be one of {BREATHY_LEVELS}")
        if self.register not in REGISTERS:
            raise ValueError(f"register must be one of {REGISTERS}")

    def as_dict(self) -> dict:
        return {
            "breath": self.breath,
            "closure": self.closure,
            "breathiness": self.breathiness,
            "register": self.register,
            "strain": self.strain,
            "simulated": self.simulated,
        }


class VoiceJudge(Protocol):
    def judge(self, audio_path: Path) -> Judgement: ...

    def explain(self, judgement: Judgement, library: LibraryResult) -> str: ...


class MockJudge:
    """Fixed answers so the page and the cross-check can be built and tested without a key."""

    def judge(self, audio_path: Path) -> Judgement:
        if not audio_path.is_file():
            raise GeminiUnavailable("录音文件不存在")
        return Judgement(
            breath="平稳（模拟）",
            closure="良好（模拟）",
            breathiness=BREATHY_NONE,
            register="真声",
            strain="没有（模拟）",
            simulated=True,
        )

    def explain(self, judgement: Judgement, library: LibraryResult) -> str:
        return "模拟数据：没有调用 Gemini，这里不做真实解释。"


class OffJudge:
    def judge(self, audio_path: Path) -> Judgement:
        raise GeminiUnavailable("没有启用 Gemini（GEMINI_PROVIDER=off）")

    def explain(self, judgement: Judgement, library: LibraryResult) -> str:
        raise GeminiUnavailable("没有启用 Gemini（GEMINI_PROVIDER=off）")


def judge_from_env() -> VoiceJudge:
    provider = os.environ.get("GEMINI_PROVIDER", "mock")
    if provider == "mock":
        return MockJudge()
    if provider == "off":
        return OffJudge()
    raise GeminiUnavailable(f"不认识的 GEMINI_PROVIDER：{provider!r}（可选 mock、off）")
