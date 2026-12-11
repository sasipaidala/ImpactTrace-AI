import { defineConfig } from "@playwright/test"

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  use: { baseURL: process.env.IMPACTTRACE_E2E_URL || "http://127.0.0.1:5173", browserName: "chromium" },
})
