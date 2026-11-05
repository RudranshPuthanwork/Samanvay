// PostToolUse hook: after Claude edits or writes a file, run the matching
// fast check on that one file. Exit code 2 sends the failure back to Claude
// so it fixes the problem before moving on. Anything unexpected exits 0 so
// the hook never blocks work because of its own error.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

const projectDir = process.env.CLAUDE_PROJECT_DIR || process.cwd();

function readStdin() {
  return new Promise((resolve) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => (data += chunk));
    process.stdin.on("end", () => resolve(data));
  });
}

function run(cmd, args) {
  const result = spawnSync(cmd, args, {
    cwd: projectDir,
    encoding: "utf8",
    timeout: 60_000,
    shell: process.platform === "win32",
  });
  return {
    status: result.status ?? 0,
    output: `${result.stdout || ""}${result.stderr || ""}`.trim(),
  };
}

function venvPython() {
  const candidates = [
    path.join(projectDir, ".venv", "Scripts", "python.exe"),
    path.join(projectDir, ".venv", "bin", "python"),
  ];
  return candidates.find((p) => existsSync(p));
}

const raw = await readStdin();
let filePath;
try {
  filePath = JSON.parse(raw)?.tool_input?.file_path;
} catch {
  process.exit(0);
}
if (!filePath) process.exit(0);

const rel = path.relative(projectDir, path.resolve(projectDir, filePath));
if (rel.startsWith("..") || path.isAbsolute(rel) || rel.includes("node_modules")) process.exit(0);

const failures = [];

// Front-end files: run the design gate on this file only.
if (/\.(tsx?|jsx?|css|html)$/.test(rel) && !rel.startsWith(".claude")) {
  const gate = path.join(projectDir, "scripts", "slop-check.mjs");
  if (existsSync(gate)) {
    const r = run("node", [gate, rel]);
    if (r.status !== 0) failures.push(`Design gate failed for ${rel}:\n${r.output}`);
  }
}

// Python files: lint this file with ruff from the project venv.
if (rel.endsWith(".py")) {
  const py = venvPython();
  if (py) {
    const r = run(py, ["-m", "ruff", "check", rel]);
    if (r.status !== 0) failures.push(`ruff failed for ${rel}:\n${r.output}`);
  }
}

if (failures.length) {
  process.stderr.write(failures.join("\n\n") + "\n");
  process.exit(2);
}
process.exit(0);
