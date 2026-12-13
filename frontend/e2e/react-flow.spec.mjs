import { expect, test } from "@playwright/test"

test.use({ actionTimeout: 10_000 })

async function openArchitecture(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  const menu = page.getByRole("button", { name: "Open navigation" })
  if (await menu.isVisible()) await menu.click()
  await page.getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name: "Architecture Intelligence", exact: true }).click()
  const graph = page.getByRole("group", { name: "Interactive dependency graph" })
  await expect(graph.getByRole("img", { name: "Graph overview" })).toBeVisible()
  return graph
}

test("selects, zooms, moves and resets architecture nodes across themes", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  const graph = await openArchitecture(page)
  const pricing = graph.getByRole("button", { name: "store.pricing", exact: true })
  await pricing.click()
  await expect(pricing).toHaveAttribute("aria-pressed", "true")
  await expect(page.getByRole("link", { name: /store\/pricing.py/ }).first()).toBeVisible()
  await expect(graph.locator(".react-flow__minimap")).toBeVisible()

  const zoomIn = graph.getByRole("button", { name: "Zoom In" })
  const width = async () => (await pricing.boundingBox()).width
  const initialWidth = await width()
  await zoomIn.click()
  await expect.poll(width).toBeGreaterThan(initialWidth)
  const fitView = graph.getByRole("button", { name: "Fit View" })
  await fitView.click()
  await expect.poll(width).toBeCloseTo(initialWidth, 0)

  // Raw pointer coordinates need the canvas inside the viewport on the longer analytics page.
  await graph.evaluate(element => element.scrollIntoView({ block: "center", behavior: "instant" }))
  const initialX = (await pricing.boundingBox()).x
  const bounds = await graph.boundingBox()
  await page.mouse.move(bounds.x + 14, bounds.y + 14)
  await page.mouse.down()
  await page.mouse.move(bounds.x + 48, bounds.y + 32, { steps: 5 })
  await page.mouse.up()
  await expect.poll(async () => (await pricing.boundingBox()).x).toBeGreaterThan(initialX)
  await fitView.click()
  await expect.poll(async () => (await pricing.boundingBox()).x).toBeCloseTo(initialX, 0)

  const position = () => pricing.evaluate(node => node.style.transform)
  const initialPosition = await position()
  await pricing.scrollIntoViewIfNeeded()
  const { x, y, width: nodeWidth, height } = await pricing.boundingBox()
  const center = { x: x + nodeWidth / 2, y: y + height / 2 }
  await page.mouse.move(center.x, center.y)
  await page.mouse.down()
  await page.mouse.move(center.x + 42, center.y + 24, { steps: 5 })
  await page.mouse.up()
  await expect.poll(position).not.toBe(initialPosition)
  await graph.getByRole("button", { name: "Reset layout" }).click()
  await expect.poll(position).toBe(initialPosition)

  const canvas = graph.locator(".react-flow")
  const backgrounds = await Promise.all([canvas, pricing, zoomIn].map(
    locator => locator.evaluate(element => getComputedStyle(element).backgroundColor),
  ))
  await page.getByRole("button", { name: /Switch to .* theme/ }).click()
  for (const [index, locator] of [canvas, pricing, zoomIn].entries()) {
    await expect(locator).not.toHaveCSS("background-color", backgrounds[index])
  }
  await graph.screenshot({ path: testInfo.outputPath("architecture.png") })

  await page.getByLabel("Graph layout").selectOption("grid")
  await expect.poll(position).not.toBe(initialPosition)
  await page.getByLabel("Find components").fill("store.pricing")
  await expect(graph.getByRole("button", { name: /^store\./ })).toHaveCount(1)
  await expect(pricing).toBeVisible()
})

test.describe("mobile architecture", () => {
  test.use({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  })

  test("fits and operates on a narrow touch viewport", async ({ page }, testInfo) => {
    const graph = await openArchitecture(page)
    const initialBounds = await graph.boundingBox()
    expect(initialBounds.x).toBeGreaterThanOrEqual(0)
    expect(initialBounds.x + initialBounds.width).toBeLessThanOrEqual(390)
    await graph.getByRole("button", { name: "Fit View" }).tap()
    const pricing = graph.getByRole("button", { name: "store.pricing", exact: true })
    await pricing.tap()
    await expect(pricing).toHaveAttribute("aria-pressed", "true")
    await page.getByRole("button", { name: "Expand", exact: true }).tap()
    await expect.poll(async () => (await graph.boundingBox()).height).toBeGreaterThan(initialBounds.height)
    await graph.screenshot({ path: testInfo.outputPath("architecture-mobile.png") })
  })
})
