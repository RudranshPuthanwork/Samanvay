import type { ClientMessage, Report, ServerMessage } from "../types";
import type { Listener, Transport } from "./transport";
import { nextId } from "./transport";

/** What the worker sends. Everything about the mission is the same JSON the server speaks. */
export type FromWorker =
  | { kind: "progress"; text: string }
  | { kind: "ready" }
  | { kind: "messages"; text: string }
  | { kind: "answer"; id: number; text: string }
  | { kind: "failure"; text: string };

export type ToWorker = { kind: "request"; text: string } | { kind: "ask"; id: number; what: "report" | "log" };

/** The same Python planner, running inside this page in a Web Worker. */
export function browserTransport(): Transport {
  let worker: Worker | null = null;
  let ready = false;
  let asked = 0;
  const waiting = new Map<number, (text: string) => void>();
  const post = (message: ToWorker) => worker?.postMessage(message);
  const ask = (what: "report" | "log") =>
    new Promise<string>((resolve, reject) => {
      if (!ready) return reject(new Error("the mission has not started"));
      asked += 1;
      waiting.set(asked, resolve);
      post({ kind: "ask", id: asked, what });
    });

  return {
    kind: "browser",
    id: nextId(),
    open: (listener: Listener) => {
      worker = new Worker(new URL("../worker/mission.worker.ts", import.meta.url), { type: "module" });
      worker.onmessage = ({ data }: MessageEvent<FromWorker>) => {
        if (data.kind === "progress") listener.onProgress(data.text);
        else if (data.kind === "ready") {
          ready = true;
          listener.onLink(true);
        } else if (data.kind === "messages") {
          (JSON.parse(data.text) as ServerMessage[]).forEach(listener.onMessage);
        } else if (data.kind === "answer") {
          waiting.get(data.id)?.(data.text);
          waiting.delete(data.id);
        } else {
          listener.onLink(false);
          listener.onProgress(`The planner could not start in this browser: ${data.text}. A recording still works.`);
        }
      };
      worker.onerror = (event) => {
        listener.onLink(false);
        listener.onProgress(`The planner could not start in this browser: ${event.message}. A recording still works.`);
      };
    },
    send: (message: ClientMessage) => {
      if (!ready) return "Not sent. The planner is still loading.";
      post({ kind: "request", text: JSON.stringify(message) });
      return null;
    },
    report: async () => JSON.parse(await ask("report")) as Report,
    log: async () => new Blob([await ask("log")], { type: "application/x-ndjson" }),
    close: () => {
      ready = false;
      worker?.terminate();
      worker = null;
    },
  };
}
