import { expect, test } from "@playwright/test"

async function demo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByText("DEMO DATA", { exact: true })).toBeVisible()
}

test("minimap shows dependencies and tracks the graph viewport and selection", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await demo(page)
  await page.getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name: "Architecture Intelligence", exact: true }).click()
  const graph = page.getByRole("group", { name: "Interactive dependency graph" })
  const mini = graph.getByRole("img", { name: "Graph overview" })
  await expect(mini.locator(".trace-minimap-link").first()).toHaveCSS("stroke", /rgb\(/)
  const pricing = graph.getByRole("button", { name: "store.pricing", exact: true })
  await pricing.focus()
  await page.keyboard.press("Enter")
  await expect(mini.locator(".trace-minimap-node.selected title")).toHaveText("store.pricing")
  await expect(graph.locator(".trace-minimap-caption")).toHaveText("store.pricing")
  await expect(graph.getByRole("button", { name: "store.pricing", exact: true })).toHaveAttribute("aria-pressed", "true")
  await expect(page.getByRole("link", { name: /store\/pricing.py/ }).first()).toBeVisible()

  const mask = mini.locator(".react-flow__minimap-mask")
  await graph.getByRole("button", { name: "Fit View" }).click()
  const fitted = await mask.getAttribute("d")
  await graph.getByRole("button", { name: "Zoom In" }).click()
  await expect(mask).not.toHaveAttribute("d", fitted)
  await mini.scrollIntoViewIfNeeded()
  const bounds = await mini.boundingBox()
  const transform = graph.locator(".react-flow__viewport")
  const beforePan = await transform.getAttribute("style")
  await page.mouse.move(bounds.x + 12, bounds.y + 12)
  await page.mouse.down()
  await page.mouse.move(bounds.x + 34, bounds.y + 28, { steps: 5 })
  await page.mouse.up()
  await expect(transform).not.toHaveAttribute("style", beforePan)
  await graph.getByRole("button", { name: "Fit View" }).click()
  await expect(mask).toHaveAttribute("d", fitted)
})

test("mobile compact graphs show readable components and real links", async ({ browser }, testInfo) => {
  const page = await browser.newPage({
    baseURL: testInfo.project.use.baseURL,
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: "light",
  })
  try {
    await page.goto("/")
    const landing = page.locator(".hero").getByRole("group", { name: "Interactive dependency graph" })
    const label = landing.getByRole("button", { name: "store.pricing.discounted_total", exact: true }).locator("strong")
    await expect(label).toHaveText("discounted_total")
    await expect.poll(async () => (await label.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(11)
    await expect(landing.locator(".react-flow__edge-path")).toHaveCount(4)
    await landing.getByRole("button", { name: "store.api.post_checkout", exact: true }).tap()
    await expect(page.locator(".preview-evidence")).toContainText("store/api.py")

    await page.getByRole("button", { name: "Explore live demo" }).tap()
    const preview = page.locator(".dashboard-grid").getByRole("group", { name: "Interactive dependency graph" })
    await preview.getByRole("button", { name: "store.pricing", exact: true }).tap()
    await expect(preview.locator('[aria-label="Edge from store.pricing to store.validation"]').first()).toBeAttached()
    await expect(page.getByRole("link", { name: "View source" })).toBeVisible()
    await page.getByRole("button", { name: "Open navigation" }).tap()
    await page.getByRole("navigation", { name: "Workspace navigation" })
      .getByRole("link", { name: "Architecture Intelligence", exact: true }).tap()
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light")
    await expect(page.getByRole("img", { name: "Graph overview" })).toBeVisible()
  } finally {
    await page.close()
  }
})
