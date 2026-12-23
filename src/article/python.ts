import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

export interface FigureRequest {
  id: number;
  name: string;
  given: string;
}

export type FigureAnswer =
  | { kind: "progress"; text: string }
  | { kind: "ready" }
  | { kind: "answer"; id: number; text: string; ms: number }
  | { kind: "refused"; id: number; text: string }
  | { kind: "failure"; text: string };

type Settle = { resolve: (answer: { text: string; ms: number }) => void; reject: (error: Error) => void };

/** One Python for the whole page. It starts with the first figure that is touched. */
let worker: Worker | null = null;
let loading = "";
let broken: string | null = null;
let count = 0;
const waiting = new Map<number, Settle>();
const listeners = new Set<() => void>();

function tell(text: string) {
  loading = text;
  listeners.forEach((listener) => listener());
}

function fail(text: string) {
  broken = `Python could not start in this browser: ${text}. The saved figures stay readable.`;
  waiting.forEach(({ reject }) => reject(new Error(broken ?? text)));
  waiting.clear();
  tell("");
}

function start(): Worker {
  const started = new Worker(new URL("../worker/article.worker.ts", import.meta.url), { type: "module" });
  started.onmessage = ({ data }: MessageEvent<FigureAnswer>) => {
    if (data.kind === "progress") tell(data.text);
    else if (data.kind === "ready") tell("");
    else if (data.kind === "failure") fail(data.text);
    else {
      const settle = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.kind === "answer") settle?.resolve({ text: data.text, ms: data.ms });
      else settle?.reject(new Error(data.text));
    }
  };
  started.onerror = (event) => fail(event.message);
  return started;
}

function ask(name: string, given: unknown[]): Promise<{ text: string; ms: number }> {
  if (broken) return Promise.reject(new Error(broken));
  worker ??= start();
  count += 1;
  const id = count;
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    worker?.postMessage({ id, name, given: JSON.stringify(given) } satisfies FigureRequest);
  });
}

export interface Live<T> {
  value: T;
  /** Ask Python again. While it works, only the latest request is kept. */
  run: (...given: unknown[]) => void;
  busy: boolean;
  note: string;
}

/** A figure that opens with a saved answer and gets every later one from Python. */
export function useFigure<T>(name: string, opening: T): Live<T> {
  const [value, setValue] = useState(opening);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const next = useRef<unknown[] | null>(null);
  const working = useRef(false);
  const shown = useRef(true);
  const progress = useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => loading,
  );
  useEffect(() => {
    shown.current = true;
    return () => {
      shown.current = false;
    };
  }, []);

  const run = useCallback(
    async (...given: unknown[]) => {
      next.current = given;
      if (working.current) return;
      working.current = true;
      setBusy(true);
      while (next.current && shown.current) {
        const request = next.current;
        next.current = null;
        try {
          const { text, ms } = await ask(name, request);
          setValue(JSON.parse(text) as T);
          setNote(
            `Computed in this browser in ${ms < 1000 ? `${Math.max(1, Math.round(ms))} ms` : `${(ms / 1000).toFixed(1)} s`}`,
          );
        } catch (error) {
          setNote((error as Error).message);
        }
      }
      working.current = false;
      setBusy(false);
    },
    [name],
  );
  return {
    value,
    run,
    busy,
    note: busy ? progress || "Computing" : note || "Saved answer. Change something to run the code.",
  };
}
