// Piano keyboard: draws the layout from /api/keyboard and plays notes with Web Audio.
// Note math and the computer-key mapping live in backend/app/keyboard.py.
import { debug } from "./debug";

type PianoKey = { midi: number; name: string; hz: number; black: boolean; whiteIndex: number };
type Layout = {
  keys: PianoKey[];
  bases: number[];
  defaultBase: number;
  baseNames: Record<string, string>;
  keyMaps: Record<string, Record<string, number>>;
  octaveDownKey: string;
  octaveUpKey: string;
};

const BLACK_WIDTH_SHARE = 0.6; // black key width relative to a white key

export async function setupKeyboard(): Promise<void> {
  const container = document.querySelector<HTMLElement>("#piano")!;
  const octaveLabel = document.querySelector<HTMLElement>("#keyboard-octave")!;
  const layout = (await (await fetch("/api/keyboard")).json()) as Layout;

  const whiteCount = layout.keys.filter((k) => !k.black).length;
  const elements = new Map<number, HTMLElement>();
  for (const key of layout.keys) {
    const el = document.createElement("div");
    el.className = key.black ? "key black" : "key white";
    el.dataset.midi = String(key.midi);
    el.dataset.note = key.name;
    const width = 100 / whiteCount;
    if (key.black) {
      el.style.left = `${(key.whiteIndex + 1) * width - (width * BLACK_WIDTH_SHARE) / 2}%`;
      el.style.width = `${width * BLACK_WIDTH_SHARE}%`;
    } else {
      el.style.left = `${key.whiteIndex * width}%`;
      el.style.width = `${width}%`;
      const name = document.createElement("span");
      name.className = "note-name";
      name.textContent = key.name;
      el.append(name);
    }
    const hint = document.createElement("span");
    hint.className = "computer-key";
    el.append(hint);
    container.append(el);
    elements.set(key.midi, el);
  }

  const synth = new Synth();
  const hzByMidi = new Map(layout.keys.map((k) => [k.midi, k.hz]));
  let base = layout.defaultBase;

  function press(midi: number): void {
    synth.start(midi, hzByMidi.get(midi)!);
    elements.get(midi)!.classList.add("down");
    debug.playedNotes.push(elements.get(midi)!.dataset.note!);
  }
  function release(midi: number): void {
    synth.stop(midi);
    elements.get(midi)!.classList.remove("down");
  }

  function showOctave(): void {
    const mapping = layout.keyMaps[String(base)];
    const notes = Object.values(mapping);
    const low = layout.keys.find((k) => k.midi === Math.min(...notes))!.name;
    const high = layout.keys.find((k) => k.midi === Math.max(...notes))!.name;
    octaveLabel.textContent = `电脑键盘：${low}–${high}（Z 降八度，X 升八度）`;
    for (const el of elements.values()) {
      el.classList.remove("mapped");
      el.querySelector(".computer-key")!.textContent = "";
    }
    for (const [computerKey, midi] of Object.entries(mapping)) {
      const el = elements.get(midi)!;
      el.classList.add("mapped");
      el.querySelector(".computer-key")!.textContent = computerKey.toUpperCase();
    }
  }

  // Mouse: press on pointerdown, release on pointerup or when the pointer leaves the key.
  let pointerMidi: number | null = null;
  container.addEventListener("pointerdown", (event) => {
    const el = (event.target as HTMLElement).closest<HTMLElement>(".key");
    if (!el) return;
    pointerMidi = Number(el.dataset.midi);
    press(pointerMidi);
  });
  const releasePointer = () => {
    if (pointerMidi !== null) release(pointerMidi);
    pointerMidi = null;
  };
  container.addEventListener("pointerup", releasePointer);
  container.addEventListener("pointerleave", releasePointer);

  // Computer keyboard. The note pressed is remembered per key, so shifting the octave while a
  // key is held still releases the right note.
  const held = new Map<string, number>();
  window.addEventListener("keydown", (event) => {
    if (event.repeat || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
    const key = event.key.toLowerCase();
    const index = layout.bases.indexOf(base);
    if (key === layout.octaveDownKey || key === layout.octaveUpKey) {
      const next = layout.bases[index + (key === layout.octaveUpKey ? 1 : -1)];
      if (next !== undefined) {
        base = next;
        showOctave();
      }
      return;
    }
    const midi = layout.keyMaps[String(base)][key];
    if (midi === undefined || held.has(key)) return;
    held.set(key, midi);
    press(midi);
  });
  window.addEventListener("keyup", (event) => {
    const key = event.key.toLowerCase();
    const midi = held.get(key);
    if (midi === undefined) return;
    held.delete(key);
    release(midi);
  });
  window.addEventListener("blur", () => {
    for (const midi of held.values()) release(midi);
    held.clear();
  });

  showOctave();
  container.dataset.ready = "true";
}

// A plain piano-like tone: triangle wave with a short attack and a decay while held.
class Synth {
  private context: AudioContext | null = null;
  private voices = new Map<number, { osc: OscillatorNode; gain: GainNode }>();

  start(midi: number, hz: number): void {
    this.context ??= new AudioContext();
    const ctx = this.context;
    void ctx.resume();
    this.stop(midi);
    const osc = new OscillatorNode(ctx, { type: "triangle", frequency: hz });
    const gain = new GainNode(ctx, { gain: 0 });
    const now = ctx.currentTime;
    gain.gain.linearRampToValueAtTime(0.3, now + 0.01);
    gain.gain.setTargetAtTime(0.12, now + 0.01, 0.4);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    this.voices.set(midi, { osc, gain });
    debug.lastOscillatorHz = osc.frequency.value;
  }

  stop(midi: number): void {
    const voice = this.voices.get(midi);
    if (!voice || !this.context) return;
    const now = this.context.currentTime;
    voice.gain.gain.cancelScheduledValues(now);
    voice.gain.gain.setTargetAtTime(0, now, 0.05);
    voice.osc.stop(now + 0.3);
    this.voices.delete(midi);
  }
}
