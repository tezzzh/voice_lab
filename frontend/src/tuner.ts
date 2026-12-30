// Tuner panel: streams 50 ms batches to /api/tuner and shows the backend's answer.
// All pitch logic lives in backend/app/pitch.py and backend/app/tuner.py.
import { openMic, type Mic } from "./mic";
import { debug } from "./debug";

type TunerReply = {
  status: "silent" | "unstable" | "out_of_range" | "stable";
  hz?: number;
  note?: string;
  cents?: number;
};

const CHUNK_SECONDS = 0.05;

export function setupTuner(): void {
  const button = document.querySelector<HTMLButtonElement>("#tuner-toggle")!;
  const noteEl = document.querySelector<HTMLElement>("#tuner-note")!;
  const hzEl = document.querySelector<HTMLElement>("#tuner-hz")!;
  const centsEl = document.querySelector<HTMLElement>("#tuner-cents")!;
  const statusEl = document.querySelector<HTMLElement>("#tuner-status")!;

  let mic: Mic | null = null;
  let socket: WebSocket | null = null;
  const sentAt: number[] = []; // send times waiting for a reply, oldest first

  function show(reply: TunerReply): void {
    hzEl.textContent = reply.hz === undefined ? "—" : `${reply.hz.toFixed(1)} Hz`;
    if (reply.status === "stable") {
      noteEl.textContent = reply.note!;
      const cents = reply.cents!;
      centsEl.textContent = `${cents > 0 ? "+" : ""}${cents} 音分`;
      statusEl.textContent = Math.abs(cents) <= 10 ? "准" : cents > 0 ? "偏高" : "偏低";
    } else {
      noteEl.textContent = reply.status === "silent" ? "—" : "不确定";
      centsEl.textContent = "—";
      statusEl.textContent = {
        silent: "没有检测到声音",
        unstable: "音高不稳定",
        out_of_range: "超出 E2–C6",
      }[reply.status];
    }
  }

  async function start(): Promise<void> {
    button.disabled = true;
    socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/tuner`);
    await new Promise<void>((resolve, reject) => {
      socket!.onopen = () => resolve();
      socket!.onerror = () => reject(new Error("tuner WebSocket failed"));
    });
    socket.onmessage = (event: MessageEvent<string>) => {
      const sent = sentAt.shift();
      show(JSON.parse(event.data) as TunerReply);
      if (sent !== undefined) debug.tunerLatencyMs.push(performance.now() - sent);
    };
    socket.onclose = () => void stop();

    mic = await openMic(CHUNK_SECONDS, ({ samples, dropouts }) => {
      debug.audioDropouts = dropouts;
      if (socket?.readyState !== WebSocket.OPEN) return;
      sentAt.push(performance.now());
      socket.send(samples.buffer as ArrayBuffer);
    });
    socket.send(JSON.stringify({ sampleRate: mic.sampleRate }));
    button.textContent = "停止调音器";
    button.disabled = false;
  }

  async function stop(): Promise<void> {
    const [oldMic, oldSocket] = [mic, socket];
    mic = null;
    socket = null;
    sentAt.length = 0;
    if (oldSocket) {
      oldSocket.onclose = null;
      oldSocket.close();
    }
    await oldMic?.stop();
    button.textContent = "开始调音器";
    statusEl.textContent = "已停止";
  }

  button.addEventListener("click", () => {
    const action = mic ? stop() : start();
    action.catch((error: unknown) => {
      statusEl.textContent = `出错：${error instanceof Error ? error.message : String(error)}`;
      button.disabled = false;
      void stop();
    });
  });
}
