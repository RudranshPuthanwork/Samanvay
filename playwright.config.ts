import { defineConfig } from "@playwright/test";

// The tests run against the real website build, with the headers of vercel.json.
export default defineConfig({
  testDir: "e2e",
  timeout: 180_000,
  workers: 1,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.SITE_URL ?? "http://127.0.0.1:4173",
    viewport: { width: 1366, height: 768 },
    trace: "retain-on-failure",
    launchOptions: {
      args: ["--enable-unsafe-swiftshader", "--use-gl=angle", "--use-angle=swiftshader"],
      ...(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {}),
    },
  },
  ...(process.env.SITE_URL
    ? {}
    : { webServer: { command: "npm run site", url: "http://127.0.0.1:4173", reuseExistingServer: true } }),
});
