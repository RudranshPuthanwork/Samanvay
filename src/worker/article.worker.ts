/// <reference lib="webworker" />
import type { FigureAnswer, FigureRequest } from "../article/python";
import { reason, startPython } from "./python";

declare const self: DedicatedWorkerGlobalScope;

type Call = (name: string, given: string) => string;

const post = (message: FigureAnswer) => self.postMessage(message);

async function boot(): Promise<Call> {
  const { python } = await startPython((text) => post({ kind: "progress", text }));
  python.runPython("from samanvay.run.article import call");
  post({ kind: "ready" });
  return python.globals.get("call") as Call;
}

const started = boot();
started.catch((error: Error) => post({ kind: "failure", text: reason(error) }));

self.onmessage = async ({ data }: MessageEvent<FigureRequest>) => {
  const call = await started.catch(() => null);
  if (!call) return;
  const from = performance.now();
  try {
    const text = call(data.name, data.given);
    post({ kind: "answer", id: data.id, text, ms: performance.now() - from });
  } catch (error) {
    post({ kind: "refused", id: data.id, text: reason(error as Error) });
  }
};
