/// <reference lib="webworker" />
import type { FromWorker, ToWorker } from "../lib/browser";

declare const self: DedicatedWorkerGlobalScope;

/** Written by scripts/build-runtime.mjs next to the files it lists. */
interface Manifest {
  pyodide: string;
  rollouts: number;
  files: { name: string; bytes: number }[];
}

interface Session {
  opening: () => string;
  receive: (text: string) => string;
  step: () => string;
  pace: () => number;
  report: () => string;
  log: () => string;
}

interface Pyodide {
  unpackArchive: (data: ArrayBuffer, format: string, options?: { extractDir: string }) => void;
  runPython: (code: string) => unknown;
  globals: { get: (name: string) => unknown };
}

const RUNTIME = new URL("/runtime/", self.location.origin).href;
const post = (message: FromWorker) => self.postMessage(message);
const megabytes = (bytes: number) => (bytes / 1e6).toFixed(0);

async function boot(): Promise<Session> {
  const listed = await fetch(`${RUNTIME}manifest.json`);
  if (!listed.ok || !listed.headers.get("content-type")?.includes("json")) {
    throw new Error("the Python runtime is not installed on this site");
  }
  const manifest = (await listed.json()) as Manifest;
  const total = manifest.files.reduce((sum, file) => sum + file.bytes, 0);
  let loaded = 0;
  const told = new Set<string>();
  const tell = () => {
    const text = `Loading the Python runtime, ${megabytes(loaded)} of ${megabytes(total)} MB`;
    if (!told.has(text)) post({ kind: "progress", text });
    told.add(text);
  };
  tell();
  const download = async ({ name, bytes }: { name: string; bytes: number }): Promise<ArrayBuffer> => {
    const answer = await fetch(RUNTIME + name);
    if (!answer.ok || !answer.body) throw new Error(`${name} did not load (${answer.status})`);
    const parts: Uint8Array<ArrayBuffer>[] = [];
    let seen = 0;
    const reader = answer.body.getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      seen += value.length;
      loaded += value.length;
      tell();
    }
    loaded += bytes - seen;
    return new Blob(parts).arrayBuffer();
  };
  // All at once. Pyodide then finds its own files in the browser cache.
  const files = new Map(
    await Promise.all(manifest.files.map(async (file) => [file.name, await download(file)] as const)),
  );
  post({ kind: "progress", text: "Starting Python" });
  const { loadPyodide } = (await import(/* @vite-ignore */ `${RUNTIME}pyodide.mjs`)) as {
    loadPyodide: (options: { indexURL: string }) => Promise<Pyodide>;
  };
  const python = await loadPyodide({ indexURL: RUNTIME });
  post({ kind: "progress", text: "Loading the planner" });
  const packages = files.get("packages.zip");
  if (!packages) throw new Error("the planner is missing from the runtime");
  const site = python.runPython("import site; site.getsitepackages()[0]") as string;
  python.unpackArchive(packages, "zip", { extractDir: site });
  python.runPython(`import samanvay.run.local as local\nsession = local.LocalSession(${manifest.rollouts})`);
  return python.globals.get("session") as Session;
}

let session: Session | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
let due = 0;

const tellAll = (text: string) => {
  if (text !== "[]") post({ kind: "messages", text });
};

/** One simulated second after another, at the chosen speed or as fast as this machine can. */
function schedule() {
  clearTimeout(timer);
  const pace = 1000 * (session?.pace() ?? 0);
  if (pace === 0) return;
  due = Math.max(performance.now(), due + pace);
  timer = setTimeout(() => {
    if (session) tellAll(session.step());
    schedule();
  }, due - performance.now());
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
    // Python errors come with a long trace. The last line says what happened.
    post({ kind: "failure", text: error.message.trim().split("\n").at(-1) ?? "unknown cause" });
  });
