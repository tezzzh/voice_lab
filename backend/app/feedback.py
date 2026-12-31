"""Practice feedback: library numbers, model judgement, and the cross-check between them.

The library result is always returned. If the model fails for any reason (no key, timeout,
error), its column carries the reason and the rest of the feedback is unchanged.

Cross-check rule for breathiness (漏气): the two sides "agree in direction" when both say
none, or both say some (轻微 and 明显 count as the same direction). Otherwise the item is
"不确定". If the library has no HNR (too little voiced sound), there is nothing to compare.
"""

import asyncio
from pathlib import Path

from app import acoustics
from app.gemini import GeminiUnavailable, VoiceJudge

MODEL_TIMEOUT_S = 60.0
UNCERTAIN = "不确定"


def breathiness_direction(level: str) -> bool:
    return level != acoustics.BREATHY_NONE


def cross_check(library: acoustics.LibraryResult, model: dict | None) -> dict:
    if model is None:
        return {"breathiness": None, "note": "Gemini 没有结果，无法比对"}
    if library.breathiness is None:
        return {"breathiness": None, "note": "专业库没有足够的发声片段，无法比对"}
    model_level = model["breathiness"]
    both = f"漏气：专业库为「{library.breathiness}」，Gemini 为「{model_level}」"
    if breathiness_direction(library.breathiness) != breathiness_direction(model_level):
        return {"breathiness": UNCERTAIN, "note": f"{both}，方向不一致"}
    return {"breathiness": library.breathiness, "note": f"{both}，方向一致"}


async def _call_model(judge: VoiceJudge, path: Path, library: acoustics.LibraryResult) -> dict:
    # Step 1 sends only the audio. The library result is used only in step 2.
    judgement = await asyncio.to_thread(judge.judge, path)
    explanation = await asyncio.to_thread(judge.explain, judgement, library)
    return {**judgement.as_dict(), "explanation": explanation}


async def build(
    path: Path,
    judge: VoiceJudge | None,
    timeout_s: float = MODEL_TIMEOUT_S,
    unavailable_reason: str = "没有可用的 Gemini 客户端",
) -> dict:
    library = await asyncio.to_thread(acoustics.analyse_file, path)
    model = None
    model_error = None
    if judge is None:
        model_error = unavailable_reason
    else:
        try:
            model = await asyncio.wait_for(_call_model(judge, path, library), timeout_s)
        except TimeoutError:
            model_error = f"Gemini 超过 {timeout_s:g} 秒没有返回"
        except GeminiUnavailable as error:
            model_error = str(error)
        except Exception as error:
            # Any model failure is caught on purpose: it must never hide the library numbers.
            model_error = f"Gemini 出错：{type(error).__name__}"
    return {
        "recording": path.name,
        "library": library.as_dict(),
        "model": model,
        "modelError": model_error,
        "crossCheck": cross_check(library, model),
    }
