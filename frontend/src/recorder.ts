// Practice recording: capture raw samples, stop on click or at 2 minutes, upload once, play back.
// The backend writes the WAV file (backend/app/recordings.py). After saving, the page fires a
// "recording-saved" event so the feedback panel can start analysing.
import { openMic, type Mic } from "./mic";
import { debug } from "./debug";

const MAX_SECONDS = 120;
const BATCH_SECONDS = 0.1;

export type SavedRecording = { name: string; seconds: number; url: string };

export function setupRecorder(): void {
  const button = document.querySelector<HTMLButtonElement>("#record-toggle")!;
  const timer = document.querySelector<HTMLElement>("#record-timer")!;
  const status = document.querySelector<HTMLElement>("#record-status")!;
  const player = document.querySelector<HTMLAudioElement>("#record-player")!;

  let mic: Mic | null = null;
  // Kept as 16-bit from the start: 2 minutes is 11.5 MB this way, 23 MB as float.
  let batches: Int16Array<ArrayBuffer>[] = [];
  let samples = 0;
  let maxSamples = 0;
  let stopping = false;

  function showTime(): void {
    const seconds = mic ? samples / mic.sampleRate : 0;
    const whole = Math.floor(seconds);
    timer.textContent = `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")} / 2:00`;
  }

  async function start(): Promise<void> {
    button.disabled = true;
    batches = [];
    samples = 0;
    stopping = false;
    player.removeAttribute("src");
    player.hidden = true;
    mic = await openMic(BATCH_SECONDS, ({ samples: batch, dropouts }) => {
      debug.audioDropouts = dropouts;
      if (stopping) return;
      const room = maxSamples - samples;
      batches.push(toPcm16(batch.length > room ? batch.subarray(0, room) : batch));
      samples += Math.min(batch.length, room);
      showTime();
      if (samples >= maxSamples) void stop("到 2 分钟自动停止");
    });
    maxSamples = mic.sampleRate * MAX_SECONDS;
    status.textContent = "录音中";
    button.textContent = "停止录音";
    button.disabled = false;
    showTime();
  }

  async function stop(reason: string): Promise<void> {
    if (!mic || stopping) return;
    stopping = true;
    button.disabled = true;
    const sampleRate = mic.sampleRate;
    await mic.stop();
    mic = null;
    status.textContent = `${reason}，正在保存`;

    const pcm = new Blob(batches, { type: "application/octet-stream" });
    batches = [];
    const response = await fetch(`/api/recordings?sampleRate=${sampleRate}`, {
      method: "POST",
      body: pcm,
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail ?? `保存失败（${response.status}）`);
    const saved = body as SavedRecording;
    status.textContent = `${reason}，已保存 recordings/${saved.name}（${saved.seconds.toFixed(1)} 秒）`;
    player.src = saved.url;
    player.hidden = false;
    button.textContent = "开始录音";
    button.disabled = false;
    document.dispatchEvent(new CustomEvent<SavedRecording>("recording-saved", { detail: saved }));
  }

  button.addEventListener("click", () => {
    const action = mic ? stop("已停止") : start();
    action.catch(async (error: unknown) => {
      status.textContent = `出错：${error instanceof Error ? error.message : String(error)}`;
      await mic?.stop();
      mic = null;
      button.textContent = "开始录音";
      button.disabled = false;
    });
  });
  showTime();
}

// Float samples in [-1, 1] to 16-bit little-endian PCM (the byte order of every desktop CPU).
function toPcm16(batch: Float32Array): Int16Array<ArrayBuffer> {
  const out = new Int16Array(batch.length);
  for (let i = 0; i < batch.length; i++) {
    const s = Math.max(-1, Math.min(1, batch[i]));
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out;
}
