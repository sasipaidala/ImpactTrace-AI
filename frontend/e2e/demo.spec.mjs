import { expect, test } from "@playwright/test"

test("demo source to change impact to incident report", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  await expect(page.getByText("DEMO DATA", { exact: true })).toBeVisible()

  const nav = page.getByRole("navigation", { name: "Workspace navigation" })
  await nav.getByRole("link", { name: "Architecture Intelligence", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Architecture intelligence" })).toBeVisible()
  await page.getByRole("button", { name: "store.pricing", exact: true }).focus()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("link", { name: /store\/pricing.py/ }).first()).toBeVisible()
  await page.getByRole("link", { name: "Simulate edit" }).click()
  await page.getByRole("button", { name: "Try sample fix" }).click()
  await page.getByRole("button", { name: "Analyze proposed change" }).click()
  await expect(page.getByRole("heading", { name: "Affected components" })).toBeVisible()
  await expect(page.getByText("store.services.checkout", { exact: true }).first()).toBeVisible()

  await nav.getByRole("link", { name: "Log explorer" }).click()
  await page.getByLabel("Log file").setInputFiles({
    name: "checkout.log", mimeType: "text/plain", buffer: Buffer.from(
      '2026-12-10T08:42:00Z ERROR demo failure\nTraceback (most recent call last):\n' +
      '  File "/srv/store/pricing.py", line 8, in discounted_total\nZeroDivisionError: integer division or modulo by zero\n'
    ),
  })
  await page.getByRole("button", { name: "Upload and analyze" }).click()
  await expect(page.getByText(/Processed 1 record/)).toBeVisible()
  await page.getByRole("link", { name: "View incidents" }).click()
  await page.getByRole("button", { name: /ZeroDivisionError/ }).first().click()
  await expect(page.getByRole("heading", { name: "Correlated changes" })).toBeVisible()
  await expect(page.getByText("Accept fractional discounts in checkout").first()).toBeVisible()

  await page.getByRole("link", { name: "Incident report" }).click()
  await page.getByRole("button", { name: "Generate report" }).click()
  const pending = page.waitForEvent("download")
  await page.getByRole("button", { name: "Download PDF", exact: true }).click()
  const pdf = await pending
  expect(pdf.suggestedFilename()).toMatch(/ImpactTrace-.*\.pdf$/)
})

test("theme, command palette and public auth routes", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Get started" }).click()
  await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible()
  await page.getByRole("button", { name: "Explore demo workspace" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  const color = await page.locator("html").getAttribute("data-theme")
  await page.getByRole("button", { name: /Switch to .* theme/ }).click()
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", color)
  await page.keyboard.press("Control+k")
  await page.getByRole("textbox", { name: "Search pages and symbols" }).fill("code explorer")
  await page.keyboard.press("Enter")
  await expect(page.getByRole("heading", { name: "Code explorer" })).toBeVisible()
})
