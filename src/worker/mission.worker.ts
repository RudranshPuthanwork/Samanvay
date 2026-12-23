/// <reference lib="webworker" />
import type { FromWorker, ToWorker } from "../lib/browser";
import { reason, startPython } from "./python";

declare const self: DedicatedWorkerGlobalScope;

interface Session {
  opening: () => string;
  receive: (text: string) => string;
  step: () => string;
  pace: () => number;
  report: () => string;
  log: () => string;
}

const post = (message: FromWorker) => self.postMessage(message);

async function boot(): Promise<Session> {
  const { python, rollouts } = await startPython((text) => post({ kind: "progress", text }));
  python.runPython(`import samanvay.run.local as local\nsession = local.LocalSession(${rollouts})`);
  return python.globals.get("session") as Session;
}

let session: Session | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
const MAX_LAG_MS = 1000; // Time lost to a slow forecast is made up for, up to this much
let last = 0; // When the latest step was due

const tellAll = (text: string) => {
  if (text !== "[]") post({ kind: "messages", text });
};

/** One simulated second after another, at the chosen speed or as fast as this machine can. */
function schedule() {
  clearTimeout(timer);
  const pace = 1000 * (session?.pace() ?? 0);
  const now = performance.now();
  if (pace === 0) {
    last = now;
    return;
  }
  const due = Math.max(now - MAX_LAG_MS, last + pace);
  timer = setTimeout(() => {
    last = due;
    if (session) tellAll(session.step());
    schedule();
  }, due - now);
}

self.onmessage = ({ data }: MessageEvent<ToWorker>) => {
  if (!session) return;
  if (data.kind === "ask") {
    post({ kind: "answer", id: data.id, text: data.what === "report" ? session.report() : session.log() });
    return;
  }
  tellAll(session.receive(data.text));
  schedule();
};

boot()
  .then((started) => {
    session = started;
    post({ kind: "ready" });
    tellAll(started.opening());
  })
  .catch((error: Error) => {
    post({ kind: "failure", text: reason(error) });
  });
