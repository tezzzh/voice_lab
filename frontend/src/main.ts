import "./debug";
import { setupFeedback } from "./feedback";
import { setupKeyboard } from "./keyboard";
import { setupRecorder } from "./recorder";
import { setupTuner } from "./tuner";

// Shows whether the Python backend answers. The E2E test reads #backend-status.
const backendStatus = document.querySelector<HTMLSpanElement>("#backend-status")!;

fetch("/api/health")
  .then((response) => response.json())
  .then((body: { status: string }) => {
    backendStatus.textContent = body.status;
  })
  .catch(() => {
    backendStatus.textContent = "error";
  });

setupTuner();
setupRecorder();
setupFeedback();
setupKeyboard().catch((error: unknown) => {
  document.querySelector("#keyboard-octave")!.textContent = `键盘加载失败：${String(error)}`;
});
