// Runs on the audio thread. Collects microphone samples into batches of `batchSize` and posts
// each batch to the page. Also counts dropouts: gaps where the audio thread skipped frames.
// The first two calls are skipped for dropout counting: the processor starts when the node is
// connected, so the first frame numbers jump once even when nothing was lost.

// TypeScript 7 ships no AudioWorklet lib, so the few globals used here are declared by hand.
declare const sampleRate: number;
declare const currentFrame: number;
declare function registerProcessor(name: string, processor: unknown): void;
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}

const BLOCK = 128; // Web Audio render quantum

class CaptureProcessor extends AudioWorkletProcessor {
  // Kept separately: posting a batch transfers (detaches) its buffer, so its length reads 0 after.
  private readonly batchSize: number;
  private batch: Float32Array;
  private filled = 0;
  private lastFrame = 0;
  private dropouts = 0;
  private calls = 0;

  constructor(options: { processorOptions: { batchSeconds: number } }) {
    super();
    this.batchSize = Math.round(sampleRate * options.processorOptions.batchSeconds);
    this.batch = new Float32Array(this.batchSize);
  }

  process(inputs: Float32Array[][]): boolean {
    this.calls += 1;
    if (this.calls > 2 && currentFrame - this.lastFrame !== BLOCK) this.dropouts += 1;
    this.lastFrame = currentFrame;

    const channel = inputs[0]?.[0];
    if (!channel) return true;
    let offset = 0;
    while (offset < channel.length) {
      const take = Math.min(channel.length - offset, this.batchSize - this.filled);
      this.batch.set(channel.subarray(offset, offset + take), this.filled);
      this.filled += take;
      offset += take;
      if (this.filled === this.batchSize) {
        const full = this.batch;
        this.port.postMessage({ samples: full, dropouts: this.dropouts }, [full.buffer]);
        this.batch = new Float32Array(this.batchSize);
        this.filled = 0;
      }
    }
    return true;
  }
}

registerProcessor("capture", CaptureProcessor);

export {};
