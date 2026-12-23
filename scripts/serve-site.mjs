// Serves dist/ the way the website host does, with the headers of vercel.json, to test the real build.
//
//   npm run build:site && npm run site     then open http://127.0.0.1:4173
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dist = path.join(root, "dist");
const port = Number(process.env.PORT ?? 4173);
const { headers } = JSON.parse(fs.readFileSync(path.join(root, "vercel.json"), "utf8"));
const rules = headers.map((rule) => ({ test: new RegExp(`^${rule.source}$`), headers: rule.headers }));
const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".mjs": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".csv": "text/csv",
  ".wasm": "application/wasm",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".pdf": "application/pdf",
};

http
  .createServer((request, response) => {
    const url = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
    let file = path.join(dist, url);
    if (!file.startsWith(dist)) return response.writeHead(400).end();
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file)) return response.writeHead(404, { "Content-Type": "text/plain" }).end("Not found");
    response.setHeader("Content-Type", TYPES[path.extname(file)] ?? "application/octet-stream");
    for (const rule of rules) if (rule.test.test(url)) rule.headers.forEach((h) => response.setHeader(h.key, h.value));
    const { size } = fs.statSync(file);
    const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range ?? "");
    if (!range) return fs.createReadStream(file).pipe(response.writeHead(200, { "Content-Length": size }));
    const [from, to] = [Number(range[1]), Math.min(size - 1, range[2] ? Number(range[2]) : size - 1)];
    response.writeHead(206, { "Content-Length": to - from + 1, "Content-Range": `bytes ${from}-${to}/${size}` });
    return fs.createReadStream(file, { start: from, end: to }).pipe(response);
  })
  .listen(port, "127.0.0.1", () => console.log(`http://127.0.0.1:${port}`));
