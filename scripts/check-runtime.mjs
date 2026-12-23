// Runs one mission in the browser runtime and one in the local Python, and compares every decision.
//
//   npm run runtime && node scripts/check-runtime.mjs [python]
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { loadPyodide } from "pyodide";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SECONDS = 600;
const CODE = `
import json
from samanvay.run.local import OBJECTIVE, LocalSession
session = LocalSession(64)
def tell(**message): session.receive(json.dumps(message))
tell(type="SIM_CONTROL", action="reset", family="F1", zone="vile_parle_west", seed=5)
tell(type="MISSION_SUBMIT", objective=OBJECTIVE)
tell(type="MISSION_CONFIRM")
for _ in range(${SECONDS}): session.step()
log = session.engine.mission.log
answer = f"{len(log.records)} decisions, last hash {log.last_hash}"
`;

const python = await loadPyodide();
const zip = fs.readFileSync(path.join(root, "public", "runtime", "packages.zip"));
const site = python.runPython("import site; site.getsitepackages()[0]");
python.unpackArchive(zip.buffer.slice(zip.byteOffset, zip.byteOffset + zip.length), "zip", { extractDir: site });
const started = performance.now();
const inBrowser = python.runPython(`${CODE}\nanswer`);
const rate = SECONDS / ((performance.now() - started) / 1000);
const local = execFileSync(process.argv[2] ?? "python", ["-c", `${CODE}\nprint(answer)`], {
  cwd: root,
  encoding: "utf8",
}).trim();
console.log(`Browser runtime: ${inBrowser} (${rate.toFixed(0)} times real time)\nLocal Python:    ${local}`);
if (inBrowser !== local) process.exitCode = 1;
