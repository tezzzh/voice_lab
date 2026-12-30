// Opens the microphone with all browser processing off and streams raw samples in batches.
import workletUrl from "./capture-worklet.ts?worker&url";

export type MicBatch = { samples: Float32Array; dropouts: number };

export type Mic = {
  sampleRate: number;
  stop: () => Promise<void>;
};

export async function openMic(batchSeconds: number, onBatch: (batch: MicBatch) => void): Promise<Mic> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      autoGainControl: false,
      noiseSuppression: false,
      echoCancellation: false,
    },
  });
  const context = new AudioContext({ sampleRate: 48000 });
  await context.audioWorklet.addModule(workletUrl);
  const source = context.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(context, "capture", {
    numberOfInputs: 1,
    numberOfOutputs: 0,
    channelCount: 1,
    channelCountMode: "explicit",
    processorOptions: { batchSeconds },
  });
  node.port.onmessage = (event: MessageEvent<MicBatch>) => onBatch(event.data);
  source.connect(node);

  return {
    sampleRate: context.sampleRate,
    stop: async () => {
      node.port.onmessage = null;
      source.disconnect();
      stream.getTracks().forEach((track) => track.stop());
      await context.close();
    },
  };
}
