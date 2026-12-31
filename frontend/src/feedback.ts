// Feedback panel: after a recording is saved, asks the backend for feedback and fills three
// columns. All analysis and the cross-check rule live in backend/app/feedback.py.
import type { SavedRecording } from "./recorder";

type Library = {
  hnrDb: number | null;
  spectralSlopeDb: number | null;
  voicedSeconds: number;
  breathiness: string | null;
};
type Model = {
  breath: string;
  closure: string;
  breathiness: string;
  register: string;
  strain: string;
  simulated: boolean;
  explanation: string;
};
type Feedback = {
  recording: string;
  library: Library;
  model: Model | null;
  modelError: string | null;
  crossCheck: { breathiness: string | null; note: string };
};

function rows(container: HTMLElement, items: [string, string][]): void {
  container.replaceChildren(
    ...items.map(([label, value]) => {
      const row = document.createElement("div");
      row.className = "fb-row";
      const l = document.createElement("span");
      l.className = "fb-label";
      l.textContent = label;
      const v = document.createElement("span");
      v.className = "fb-value";
      v.textContent = value;
      row.append(l, v);
      return row;
    }),
  );
}

const orDash = (value: number | string | null, unit = ""): string =>
  value === null ? "—（发声太少）" : `${value}${unit}`;

export function setupFeedback(): void {
  const panel = document.querySelector<HTMLElement>("#feedback")!;
  const status = document.querySelector<HTMLElement>("#feedback-status")!;
  const library = document.querySelector<HTMLElement>("#fb-library")!;
  const model = document.querySelector<HTMLElement>("#fb-model")!;
  const cross = document.querySelector<HTMLElement>("#fb-cross")!;

  async function analyse(saved: SavedRecording): Promise<void> {
    panel.dataset.state = "loading";
    status.textContent = `正在分析 ${saved.name}`;
    for (const column of [library, model, cross]) column.replaceChildren();

    const response = await fetch(`/api/recordings/${encodeURIComponent(saved.name)}/feedback`, {
      method: "POST",
    });
    if (!response.ok) throw new Error(`分析失败（${response.status}）`);
    const fb = (await response.json()) as Feedback;

    rows(library, [
      ["谐噪比 HNR", orDash(fb.library.hnrDb, " dB")],
      ["频谱斜率", orDash(fb.library.spectralSlopeDb, " dB")],
      ["发声时长", `${fb.library.voicedSeconds} 秒`],
      ["漏气（按 HNR）", orDash(fb.library.breathiness)],
    ]);

    if (fb.model) {
      rows(model, [
        ["气息", fb.model.breath],
        ["闭合", fb.model.closure],
        ["漏气", fb.model.breathiness],
        ["声区", fb.model.register],
        ["挤嗓子", fb.model.strain],
        ["说明", fb.model.explanation],
      ]);
      model.classList.toggle("simulated", fb.model.simulated);
    } else {
      rows(model, [["没有结果", fb.modelError ?? "未知原因"]]);
      model.classList.remove("simulated");
    }

    rows(cross, [
      ["漏气", fb.crossCheck.breathiness ?? "无法比对"],
      ["说明", fb.crossCheck.note],
    ]);
    status.textContent = `${fb.recording} 的反馈`;
    panel.dataset.state = "done";
  }

  document.addEventListener("recording-saved", (event) => {
    analyse((event as CustomEvent<SavedRecording>).detail).catch((error: unknown) => {
      status.textContent = `出错：${error instanceof Error ? error.message : String(error)}`;
      panel.dataset.state = "error";
    });
  });
}
