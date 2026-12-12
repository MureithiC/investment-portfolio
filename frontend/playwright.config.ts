import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:5183", screenshot: "only-on-failure" },
});
