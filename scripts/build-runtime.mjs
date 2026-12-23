// Puts the Python runtime for the browser version into public/runtime.
//
//   node scripts/build-runtime.mjs                  downloads the wheels from the Pyodide CDN
//   node scripts/build-runtime.mjs --from <folder>  takes them from an unpacked Pyodide release
//
// Every wheel is checked against the SHA-256 in Pyodide's own lock file, which npm pins.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { unzipSync, zipSync } from "fflate";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const core = path.join(root, "node_modules", "pyodide");
const out = path.join(root, "public", "runtime");
const { version } = JSON.parse(fs.readFileSync(path.join(core, "package.json"), "utf8"));
const lock = JSON.parse(fs.readFileSync(path.join(core, "pyodide-lock.json"), "utf8"));
const CDN = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;
const ROLLOUTS = 64; // The same number as on the server, so a link gives the same mission
const DOWNLOAD_MS = 120_000;

const CORE = ["pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];
const WHEELS = [
  "annotated-types",
  "cffi",
  "cryptography",
  "numpy",
  "pycparser",
  "pydantic",
  "pydantic-core",
  "scipy",
  "typing-extensions",
  "typing-inspection",
];
// The planner uses one shortest-path routine of SciPy. These are the parts that routine imports.
const SCIPY = /^scipy\.libs\/|^scipy\/(_lib|linalg|sparse)\/|^scipy\/[^/]+$|^scipy-.*\/(LICENSE|METADATA)/;
const NOT_NEEDED = /(^|\/)(tests?|__pycache__)\/|\.(pyi|h|c|a|lib|pxd|pyx|txt|f90|f|src|npz|build)$/;
const LICENCE = /licen[cs]e|copying|metadata/i;

const from = process.argv.includes("--from") ? process.argv[process.argv.indexOf("--from") + 1] : null;

async function wheel(name) {
  const entry = lock.packages[name];
  if (!entry) throw new Error(`${name} is not in the Pyodide lock file`);
  let data;
  if (from) data = fs.readFileSync(path.join(from, entry.file_name));
  else {
    const answer = await fetch(CDN + entry.file_name, { signal: AbortSignal.timeout(DOWNLOAD_MS) });
    if (!answer.ok) throw new Error(`${entry.file_name}: the CDN answered ${answer.status}`);
    data = Buffer.from(await answer.arrayBuffer());
  }
  const digest = createHash("sha256").update(data).digest("hex");
  if (digest !== entry.sha256) throw new Error(`${entry.file_name} does not match the lock file`);
  return data;
}

const bundle = {};
for (const name of WHEELS) {
  const files = unzipSync(new Uint8Array(await wheel(name)));
  for (const [file, data] of Object.entries(files)) {
    if (file.endsWith("/") || (NOT_NEEDED.test(file) && !LICENCE.test(file))) continue;
    if (name === "scipy" && !SCIPY.test(file) && !LICENCE.test(file)) continue;
    bundle[file] = data;
  }
}

// The planner itself, without the parts that need a server or run the evaluation.
const own = path.join(root, "samanvay");
for (const file of fs.readdirSync(own, { recursive: true, withFileTypes: true })) {
  if (!file.isFile() || file.parentPath.includes("__pycache__")) continue;
  const full = path.join(file.parentPath, file.name);
  const inside = path.relative(own, full).split(path.sep).join("/");
  if (inside.startsWith("server/") || inside.startsWith("eval/")) continue;
  bundle[`samanvay/${inside}`] = new Uint8Array(fs.readFileSync(full));
}

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
for (const file of CORE) fs.copyFileSync(path.join(core, file), path.join(out, file));
const mtime = new Date("2026-01-01T00:00:00Z"); // The same input gives the same file
const names = Object.keys(bundle).sort();
fs.writeFileSync(
  path.join(out, "packages.zip"),
  zipSync(Object.fromEntries(names.map((name) => [name, bundle[name]])), { level: 9, mtime }),
);

const files = [...CORE, "packages.zip"]
  .filter((name) => name !== "pyodide.mjs" && name !== "pyodide-lock.json")
  .map((name) => ({ name, bytes: fs.statSync(path.join(out, name)).size }));
fs.writeFileSync(
  path.join(out, "manifest.json"),
  `${JSON.stringify({ pyodide: version, rollouts: ROLLOUTS, files }, null, 1)}\n`,
);
const total = files.reduce((sum, file) => sum + file.bytes, 0);
console.log(`Pyodide ${version}, ${names.length} Python files, ${(total / 1e6).toFixed(1)} MB in public/runtime`);
