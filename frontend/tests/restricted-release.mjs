import assert from "node:assert/strict"
import { chromium, expect } from "@playwright/test"

const origin = process.argv[2]
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(20_000)
  await page.goto(new URL("/register", origin).href)
  await expect(page.getByRole("heading", { name: "Sign in to ImpactTrace" })).toBeVisible()
  await expect(page.getByRole("link", { name: "Create an account" })).toHaveCount(0)
  const attempt = await page.request.post(new URL("/api/v1/auth/register", origin).href, {
    headers: { origin },
    data: { email: "preview@example.test", name: "Release smoke", password: "Fixture password only" },
  })
  assert.equal(attempt.status(), 403)
  await page.getByRole("button", { name: "Explore demo workspace" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  await page.goto(new URL("/app/settings", origin).href)
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible()
  await expect(page.getByRole("link", { name: "Use your own repository" })).toHaveCount(0)
  await page.route("**/api/v1/auth/refresh", route => route.fulfill({
    status: 503, contentType: "text/html", body: "<html><title>Service quota reached</title></html>",
  }), { times: 1 })
  await page.reload()
  await expect(page.getByRole("heading", { name: "Could not restore workspace" })).toBeVisible()
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible()
  console.log("Restricted release Chromium smoke passed.")
} finally {
  await browser.close()
}
