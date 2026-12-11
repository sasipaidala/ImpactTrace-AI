import { expect, test } from "@playwright/test"

const refreshPath = "**/api/v1/auth/refresh"
const logsPath = /\/api\/v1\/logs\/[^/?]+\?/
const unavailable = "Session service is temporarily unavailable."

async function demo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
}

test("a refresh failure keeps the signed-in route available for retry", async ({ page }) => {
  await demo(page)
  await page.route(logsPath, route => route.fulfill({ status: 401, json: { detail: "Access token expired." } }), { times: 2 })
  await page.route(refreshPath, route => route.fulfill({ status: 503, json: { detail: unavailable } }), { times: 1 })
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Log explorer" }).click()

  const error = page.getByRole("alert").filter({ hasText: unavailable })
  await expect(error).toBeVisible()
  await expect(page).toHaveURL(/\/app\/logs$/)
  await expect(page.getByText("DEMO DATA", { exact: true })).toBeVisible()
  await error.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByText(/Checkout revision activated/)).toBeVisible()
  await expect(error).toBeHidden()

  await page.context().clearCookies()
  await page.route(logsPath, route => route.fulfill({ status: 401, json: { detail: "Access token expired." } }), { times: 1 })
  await page.getByRole("textbox", { name: "Message or request ID" }).fill("checkout")
  await page.getByRole("button", { name: "Filter logs" }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole("heading", { name: "Sign in to ImpactTrace" })).toBeVisible()
})

test("retry restores a deep-linked workspace after a startup network failure", async ({ page }) => {
  await demo(page)
  await page.route(refreshPath, route => route.abort("failed"), { times: 1 })
  await page.goto("/app/architecture?node=store.pricing")

  await expect(page.getByRole("heading", { name: "Could not restore workspace" })).toBeVisible()
  await expect(page.getByRole("alert")).toContainText("The backend could not be reached.")
  await page.getByRole("button", { name: "Retry" }).press("Enter")
  await expect(page).toHaveURL(/\/app\/architecture\?node=store\.pricing$/)
  await expect(page.getByRole("heading", { name: "Architecture intelligence" })).toBeVisible()
  await expect(page.getByRole("group", { name: "Interactive dependency graph" })
    .getByRole("button", { name: "store.pricing", exact: true })).toHaveAttribute("aria-pressed", "true")
})
