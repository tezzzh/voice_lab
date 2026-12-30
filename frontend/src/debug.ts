// Numbers the E2E test reads through `agent-browser eval "window.__voice"`.
export const debug = {
  tunerLatencyMs: [] as number[], // from sending a 50 ms chunk to showing its reply
  audioDropouts: 0, // frames skipped by the audio thread since the mic opened
  playedNotes: [] as string[], // piano notes pressed, in order, for example ["A4", "C3"]
  lastOscillatorHz: 0, // frequency of the last piano note started
};

(window as unknown as { __voice: typeof debug }).__voice = debug;
