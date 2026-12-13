import { expect, test } from "@playwright/test"

const price = "store.pricing.discounted_total"

async function demo(page) {
  await page.goto("/")
  const architecture = page.waitForResponse(response => /\/api\/v1\/architecture\/[^/?]+$/.test(response.url()) && response.ok())
  await page.getByRole("button", { name: "Explore live demo" }).click()
  return (await architecture).json()
}

async function openGraph(page, destination) {
  const drawer = page.getByRole("button", { name: "Open navigation" })
  if (await drawer.isVisible()) await drawer.click()
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Architecture Intelligence", exact: true }).click()
  await page.getByRole("button", { name: destination === "Dependencies" ? "Symbols" : "Modules", exact: true }).click()
  await page.getByRole("button", { name: destination === "Dependencies" ? "Grid" : "Hierarchy", exact: true }).click()
  const graph = page.getByRole("group", { name: "Interactive dependency graph" })
  await expect(graph.getByRole("img", { name: "Graph overview" })).toBeVisible()
  return graph
}

test("Dependency Explorer renders backend symbol cards and links with the Architecture minimap styles", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" })
  const data = await demo(page)
  const graph = await openGraph(page, "Dependencies")
  await expect(page.getByLabel("Graph layout")).toHaveValue("grid")
  const map = graph.getByRole("img", { name: "Graph overview" })
  const mini = map.locator(`[data-mini-node="${price}"]`)
  const body = mini.locator(".trace-minimap-body")
  const main = graph.getByRole("button", { name: price, exact: true })
  const property = (locator, name) => locator.evaluate((element, key) => getComputedStyle(element).getPropertyValue(key), name)
  await expect(graph.locator(".trace-minimap")).toHaveCSS("width", "320px")
  await page.getByRole("button", { name: "Export report" }).click()
  await expect(page.getByRole("link", { name: "Dependency report" }))
    .toHaveAttribute("href", /kind=dependencies&snapshot=/)
  await page.keyboard.press("Escape")
  await expect(mini.locator("strong")).toHaveText("discounted_total")
  await expect(map.locator("strong")).toHaveCount(data.nodes.length)
  expect(await body.getAttribute("rx")).toBe("10")
  expect(await property(body, "fill")).toBe(await property(main, "background-color"))
  expect(await property(mini.locator(".trace-node-indicator"), "background-color"))
    .toBe(await property(main.locator(".trace-node-indicator"), "background-color"))

  const paths = map.locator(".trace-minimap-link")
  await expect(paths).toHaveCount(data.edges.length)
  const edges = await paths.evaluateAll(items => items.map(path => ({
    identity: JSON.parse(path.dataset.edgeId).slice(0, 3),
    path: path.getAttribute("d"), marker: path.getAttribute("marker-end"), dashed: Boolean(path.style.strokeDasharray),
  })))
  expect(edges.map(edge => edge.identity)).toEqual(data.edges.map(edge => [edge.source, edge.target, edge.kind]))
  expect(edges.map(edge => edge.dashed)).toEqual(data.edges.map(edge => edge.certainty === "inferred"))
  expect(edges.every(edge => edge.path.startsWith("M") && edge.marker.startsWith("url(#"))).toBe(true)

  await mini.click()
  await expect(main).toHaveAttribute("aria-pressed", "true")
  await expect(mini.locator(".trace-minimap-highlight")).toBeVisible()
  await expect(graph.locator(".trace-minimap-caption")).toHaveText(price)
  const viewport = graph.locator(".react-flow__viewport")
  const viewBefore = await viewport.getAttribute("style")
  const frame = map.locator(".trace-minimap-viewport")
  const frameBefore = await frame.getAttribute("d")
  await map.press("+")
  await expect(viewport).not.toHaveAttribute("style", viewBefore)
  await expect(frame).not.toHaveAttribute("d", frameBefore)
  await graph.getByRole("button", { name: "Collapse minimap" }).press("Enter")
  await expect(map).toBeHidden()
  await graph.getByRole("button", { name: "Expand minimap" }).press("Space")
  await expect(mini).toHaveClass(/selected/)

  const dependenciesFill = await property(body, "fill")
  const architecture = await openGraph(page, "Architecture")
  const module = architecture.locator('[data-mini-node="store.pricing"]')
  await expect(module.getByText("MODULE", { exact: true })).toBeVisible()
  await module.click()
  await expect(module).toHaveClass(/selected/)
  await expect.poll(() => property(module.locator(".trace-minimap-body"), "fill")).toBe(dependenciesFill)
  await expect(architecture.locator(".trace-minimap")).toHaveCSS("width", "320px")
})

test("mobile Dependencies keeps real labels, controls and touch selection in light and dark", async ({ browser }, testInfo) => {
  const page = await browser.newPage({ baseURL: testInfo.project.use.baseURL,
    viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, colorScheme: "light", reducedMotion: "reduce" })
  try {
    await demo(page)
    const graph = await openGraph(page, "Dependencies")
    const map = graph.getByRole("img", { name: "Graph overview" })
    const mini = map.locator(`[data-mini-node="${price}"]`)
    await expect(graph.locator(".trace-minimap")).toHaveCSS("width", "232px")
    await expect(mini.locator("strong")).toHaveText("discounted_total")
    await expect(mini.locator(".trace-node-indicator")).toBeVisible()
    const bounds = await map.boundingBox()
    const zoom = await graph.getByRole("button", { name: "Zoom In" }).boundingBox()
    expect(zoom.x + zoom.width).toBeLessThan(bounds.x)
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(390)
    await mini.tap()
    await expect(graph.getByRole("button", { name: price, exact: true })).toHaveAttribute("aria-pressed", "true")
    await graph.getByRole("button", { name: "Collapse minimap" }).tap()
    await expect(map).toBeHidden()
    await graph.getByRole("button", { name: "Expand minimap" }).tap()
    await expect(mini).toHaveClass(/selected/)
    await graph.getByRole("button", { name: "Enlarge minimap" }).tap()
    await expect(graph.locator(".trace-minimap")).toHaveCSS("width", "252px")
    const fill = () => mini.locator(".trace-minimap-body").evaluate(el => getComputedStyle(el).fill)
    const light = await fill()
    await page.emulateMedia({ colorScheme: "dark" })
    await expect.poll(fill).not.toBe(light)
    await expect(mini.locator("strong")).toBeVisible()
  } finally {
    await page.close()
  }
})
