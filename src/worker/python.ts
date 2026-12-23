/** Written by scripts/build-runtime.mjs next to the files it lists. */
interface Manifest {
  pyodide: string;
  rollouts: number;
  files: { name: string; bytes: number }[];
}

export interface Python {
  unpackArchive: (data: ArrayBuffer, format: string, options?: { extractDir: string }) => void;
  runPython: (code: string) => unknown;
  globals: { get: (name: string) => unknown };
}

const RUNTIME = new URL("/runtime/", self.location.origin).href;
const megabytes = (bytes: number) => (bytes / 1e6).toFixed(0);

/** Python errors come with a long trace. The last line says what happened. */
export const reason = (error: Error) => error.message.trim().split("\n").at(-1) ?? "unknown cause";

/** Starts Python with the planner in it, inside a Web Worker. */
export async function startPython(progress: (text: string) => void): Promise<{ python: Python; rollouts: number }> {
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
    if (!told.has(text)) progress(text);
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
  progress("Starting Python");
  const { loadPyodide } = (await import(/* @vite-ignore */ `${RUNTIME}pyodide.mjs`)) as {
    loadPyodide: (options: { indexURL: string }) => Promise<Python>;
  };
  const python = await loadPyodide({ indexURL: RUNTIME });
  progress("Loading the planner");
  const packages = files.get("packages.zip");
  if (!packages) throw new Error("the planner is missing from the runtime");
  const site = python.runPython("import site; site.getsitepackages()[0]") as string;
  python.unpackArchive(packages, "zip", { extractDir: site });
  return { python, rollouts: manifest.rollouts };
}
