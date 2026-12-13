import { expect, test } from "@playwright/test"

test.use({ actionTimeout: 10_000 })

const pricingPath = "store/pricing.py"

async function enterDemo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
}

async function openWorkspacePage(page, name) {
  const menu = page.getByRole("button", { name: "Open navigation" })
  if (await menu.isVisible()) await menu.click()
  await page.getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name, exact: true }).click()
}

function pricingResponse(response) {
  const url = new URL(response.url())
  return url.pathname.startsWith("/api/v1/sources/") && url.searchParams.get("path") === pricingPath
}

test("loads repository source on demand with navigation, find, folding and theme support", async ({ page, context, baseURL }) => {
  const origin = new URL(baseURL).origin
  const scripts = []
  const pricingRequests = []
  const external = []
  await context.grantPermissions(["clipboard-read", "clipboard-write"])
  await context.route("**/*", route => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) {
      external.push(url.origin)
      return route.abort()
    }
    scripts.push(url.pathname)
    if (url.pathname.startsWith("/api/v1/sources/") && url.searchParams.get("path") === pricingPath) pricingRequests.push(url.href)
    return route.continue()
  })
  await page.emulateMedia({ colorScheme: "light" })
  await enterDemo(page)
  await openWorkspacePage(page, "Architecture Intelligence")
  await expect(page.getByRole("heading", { name: "Architecture intelligence" })).toBeVisible()
  const pricing = page.getByRole("button", { name: "store.pricing", exact: true })
  const response = page.waitForResponse(pricingResponse)
  await pricing.focus()
  await page.keyboard.press("Enter")
  const sourceLink = page.getByRole("link", { name: /store\/pricing\.py:/ }).first()
  await expect(sourceLink).toBeVisible()
  expect(scripts.some(path => /MonacoEditors|editor\.worker/.test(path))).toBe(false)

  await sourceLink.click()
  const { source } = await (await response).json()
  const viewer = page.locator(".source-editor .monaco-editor")
  const lines = viewer.locator(".view-lines")
  await expect(lines).toContainText("def discounted_total")
  await expect(viewer.locator(".line-numbers").first()).toBeVisible()
  await expect(viewer.locator(".monaco-source-highlight")).toBeVisible()
  await page.getByRole("button", { name: "Copy code", exact: true }).click()
  await expect(page.getByText("Code copied", { exact: true })).toBeVisible()
  const copied = await page.evaluate(() => navigator.clipboard.readText())
  expect(copied.replaceAll("\r\n", "\n")).toBe(source.replaceAll("\r\n", "\n"))

  const search = page.getByPlaceholder("Search files or symbols")
  await search.fill("discounted_total")
  await page.locator(".symbol-tree").getByRole("button", { name: "discounted_total" }).click()
  const symbol = page.getByLabel("Jump to symbol")
  await expect(symbol).toHaveValue("store.pricing.discounted_total")
  const definition = lines.locator(".view-line").filter({ hasText: /def\s+discounted_total/ })
  await expect.poll(async () => {
    const highlight = await viewer.locator(".monaco-source-highlight").boundingBox()
    const row = await definition.boundingBox()
    return highlight && row ? Math.abs(highlight.y - row.y) : Infinity
  }).toBeLessThan(2)

  const input = viewer.getByRole("textbox", { name: /Repository source/ })
  await input.focus()
  await page.keyboard.insertText("changed")
  await expect(lines).not.toContainText("changed")
  await page.getByRole("button", { name: "Find in file" }).click()
  const find = viewer.getByRole("dialog", { name: "Find / Replace" })
  await find.getByRole("textbox", { name: "Find", exact: true }).fill("sum(items)")
  await expect(find).toContainText("1 of 1")
  await page.keyboard.press("Escape")
  const fold = viewer.locator(".codicon-folding-expanded").first()
  await fold.click()
  await expect(lines).not.toContainText("subtotal = sum(items)")
  await viewer.locator(".codicon-folding-collapsed").first().click()
  await expect(lines).toContainText("subtotal = sum(items)")
  await page.getByRole("button", { name: "Go to line" }).click()
  const linePicker = page.getByRole("textbox", { name: /Go to line|Type a line number/ })
  await expect(linePicker).toBeVisible()
  await linePicker.press("Escape")

  await page.getByRole("button", { name: "Switch to dark theme" }).click()
  await expect(viewer).toHaveClass(/\bvs-dark\b/)
  await openWorkspacePage(page, "Settings")
  await page.getByRole("combobox", { name: "Theme", exact: true }).selectOption("system")
  await sourceLinkNavigation(page)
  await expect(viewer).toHaveClass(/\bvs\b(?!-dark)/)
  await page.emulateMedia({ colorScheme: "dark" })
  await expect(viewer).toHaveClass(/\bvs-dark\b/)
  expect(scripts.some(path => /\/assets\/MonacoEditors-.*\.js$|\/src\/MonacoEditors\.tsx$/.test(path))).toBe(true)
  expect(pricingRequests).toHaveLength(1)
  expect(external).toEqual([])
})

async function sourceLinkNavigation(page) {
  await openWorkspacePage(page, "Architecture Intelligence")
  await expect(page.getByRole("heading", { name: "Architecture intelligence" })).toBeVisible()
  await page.getByRole("button", { name: "store.pricing", exact: true }).focus()
  await page.keyboard.press("Enter")
  await page.getByRole("link", { name: /store\/pricing\.py:/ }).first().click()
}

test("compares and edits a working copy, then submits it to static analysis", async ({ page, context, baseURL }) => {
  const origin = new URL(baseURL).origin
  const workers = []
  const external = []
  const modelErrors = []
  page.on("pageerror", error => modelErrors.push(error.message))
  page.on("worker", worker => workers.push(worker.url()))
  await context.grantPermissions(["clipboard-read", "clipboard-write"])
  await context.route("**/*", route => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) {
      external.push(url.origin)
      return route.abort()
    }
    return route.continue()
  })

  await enterDemo(page)
  const before = page.waitForResponse(pricingResponse)
  await openWorkspacePage(page, "What-if simulator")
  const initialSource = await before
  const base = await initialSource.json()
  const comparison = page.locator(".monaco-diff-editor")
  const original = comparison.locator(".editor.original")
  const modified = comparison.locator(".editor.modified")
  const originalLines = original.locator(".view-lines")
  const modifiedLines = modified.locator(".view-lines")
  const analyze = page.getByRole("button", { name: "Analyze proposed change" })
  await expect(originalLines).toContainText("return subtotal // int(discount)")
  await original.getByRole("textbox", { name: /Original Python/ }).focus()
  await page.keyboard.insertText("changed")
  await expect(originalLines).not.toContainText("changed")
  await expect(analyze).toBeDisabled()

  const sample = page.getByRole("button", { name: "Try sample fix" })
  await sample.click()
  await expect(modifiedLines).toContainText("return round(subtotal * (1 - discount))")
  await expect(original.locator(".line-delete").first()).toBeVisible()
  await expect(modified.locator(".line-insert").first()).toBeVisible()
  await page.getByRole("button", { name: "Undo", exact: true }).click()
  await expect(analyze).toBeDisabled()
  await page.getByRole("button", { name: "Redo", exact: true }).click()
  await expect(analyze).toBeEnabled()
  await page.getByRole("button", { name: "Reset edit" }).click()
  await expect(analyze).toBeDisabled()
  await expect(modifiedLines).toContainText("return subtotal // int(discount)")

  await sample.click()
  await modified.getByRole("textbox", { name: /Proposed Python/ }).focus()
  await page.keyboard.press("Control+End")
  const assertion = 'raise RuntimeError("Static analysis only")'
  await page.keyboard.insertText("\n" + assertion + "\n")
  await expect(modifiedLines).toContainText(assertion)
  await page.getByRole("button", { name: "Copy proposed code" }).click()
  await expect(page.getByText("Proposed code copied", { exact: true })).toBeVisible()
  const draft = await page.evaluate(() => navigator.clipboard.readText())
  expect(draft).toContain(assertion)

  const submitted = page.waitForResponse(response => response.url().includes("/api/v1/simulations/"))
  await analyze.click()
  const analysis = await submitted
  expect(analysis.ok()).toBe(true)
  expect(analysis.request().postDataJSON()).toEqual({ path: pricingPath, proposed: draft.replaceAll("\r\n", "\n") })
  await expect(page.getByRole("heading", { name: "Affected components" })).toBeVisible()
  await expect(page.getByText("store.services.checkout", { exact: true }).first()).toBeVisible()
  await expect(originalLines).toContainText("return subtotal // int(discount)")
  expect(workers.some(url => url.startsWith(origin + "/") && /\/editor\.worker[.-]/.test(url))).toBe(true)

  await sourceLinkNavigation(page)
  await expect(page.locator(".source-editor .view-lines")).toContainText("return subtotal // int(discount)")
  const authorization = await initialSource.request().headerValue("authorization")
  const after = await page.request.get(initialSource.url(), { headers: { authorization } })
  expect(after.ok()).toBe(true)
  expect((await after.json()).source).toBe(base.source)
  expect(modelErrors).toEqual([])
  expect(external).toEqual([])
})

test.describe("mobile Monaco layout", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })

  test("keeps the diff inline and fits the source editor to the workspace", async ({ page }, testInfo) => {
    await enterDemo(page)
    await openWorkspacePage(page, "What-if simulator")
    await page.getByRole("button", { name: "Try sample fix" }).tap()
    const comparison = page.locator(".monaco-diff-editor")
    await expect(comparison.locator(".editor.modified .view-lines")).toContainText("return round")
    await expect(comparison).not.toHaveClass(/side-by-side/)
    await expect(comparison.locator(".editor.modified .line-insert").first()).toBeVisible()
    const diffBounds = await comparison.boundingBox()
    expect(diffBounds.x + diffBounds.width).toBeLessThanOrEqual(390)
    await comparison.screenshot({ path: testInfo.outputPath("monaco-inline.png") })
    await openWorkspacePage(page, "Code explorer")
    const viewer = page.locator(".source-editor .monaco-editor")
    await expect(viewer).toBeVisible()
    const sourceBounds = await viewer.boundingBox()
    expect(sourceBounds.x + sourceBounds.width).toBeLessThanOrEqual(390)
  })
})
