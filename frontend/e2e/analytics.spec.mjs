import { expect, test } from "@playwright/test"

test.use({ actionTimeout: 10_000 })

async function demo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  await expect(page.getByText("DEMO DATA", { exact: true })).toBeVisible()
}

async function navigate(page, name) {
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name, exact: true }).click()
}

function figure(page, name) {
  return page.getByRole("figure", { name, exact: true })
}

async function expectLegend(chart, values) {
  const entries = chart.getByRole("list", { name: "Chart legend" }).getByRole("listitem")
  await expect(entries).toHaveCount(Object.keys(values).length)
  const rendered = await entries.evaluateAll(items => items.map(item => [
    item.querySelector("span").textContent, Number(item.querySelector("strong").textContent),
  ]))
  expect(Object.fromEntries(rendered)).toEqual(values)
}

async function chartRows(chart) {
  await chart.locator("summary").click()
  const table = chart.getByRole("table")
  await expect(table).toBeVisible()
  return table.locator("tbody tr").evaluateAll(
    rows => rows.map(row => Array.from(row.cells, cell => cell.textContent.trim())),
  )
}

function counts(labels) {
  const result = new Map()
  for (const label of labels) result.set(label, (result.get(label) ?? 0) + 1)
  return result
}

test("overview and change analytics match snapshot data across themes and viewport sizes", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" })
  const pending = page.waitForResponse(response => {
    const url = new URL(response.url())
    return url.pathname.endsWith("/overview") && url.searchParams.has("snapshot")
  })
  const architecture = page.waitForResponse(response => response.url().includes("/api/v1/architecture/"))
  await demo(page)
  const overview = await (await pending).json()
  const composition = figure(page, "Component composition")
  await expectLegend(composition, overview.kinds)
  await expectLegend(figure(page, "Change risk"), overview.risk)
  await expectLegend(figure(page, "Incident severity"), overview.severity)
  const activity = figure(page, "Recent activity by UTC day")
  const expected = counts(overview.activity.filter(row => row.created).map(row => new Date(row.created).toISOString().slice(0, 10)))
  expect(await chartRows(activity)).toEqual([...expected].sort().map(([day, count]) => [day, String(count)]))
  await activity.locator(".recharts-bar-rectangle").first().hover()
  const tooltip = activity.locator(".recharts-tooltip-wrapper")
  await expect(tooltip).toBeVisible()
  await expect(tooltip).toContainText(String([...expected][0][1]))

  const slice = composition.locator(".recharts-sector").first()
  await expect(slice).toBeVisible()
  const fill = () => slice.evaluate(node => getComputedStyle(node).fill)
  const light = await fill()
  await page.getByRole("button", { name: "Switch to dark theme" }).click()
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark")
  await expect.poll(fill).not.toBe(light)
  await navigate(page, "Settings")
  await page.getByRole("combobox", { name: "Theme", exact: true }).selectOption("system")
  await navigate(page, "Overview")
  await expect.poll(fill).toBe(light)
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" })
  await expect.poll(fill).not.toBe(light)

  for (const width of [1024, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(async () => {
      const box = await composition.locator(".recharts-surface").first().boundingBox()
      return Boolean(box && box.width > 50 && box.x >= 0 && box.x + box.width <= width)
    }).toBe(true)
  }
  await page.setViewportSize({ width: 1440, height: 1000 })
  const graph = await (await architecture).json()
  await navigate(page, "Architecture Intelligence")
  await expectLegend(figure(page, "Components by type"), Object.fromEntries(counts(graph.nodes.map(node => node.kind))))
  const incoming = counts(graph.edges.map(edge => edge.target))
  const outgoing = counts(graph.edges.map(edge => edge.source))
  const connected = await chartRows(figure(page, "Most connected components"))
  expect(connected.length).toBeGreaterThan(0)
  for (const [node, inbound, outbound] of connected) {
    expect(Number(inbound)).toBe(incoming.get(node) ?? 0)
    expect(Number(outbound)).toBe(outgoing.get(node) ?? 0)
  }
  const complexity = await chartRows(figure(page, "Function complexity"))
  expect(complexity.reduce((sum, [, value]) => sum + Number(value), 0))
    .toBe(graph.nodes.filter(node => typeof node.complexity === "number").length)

  await navigate(page, "Impact analysis")
  const history = figure(page, "Saved risk scores over time")
  await expect(history).toContainText("At least two saved")
  const analyzed = page.waitForResponse(response => response.url().includes("/api/v1/impacts/") && response.request().method() === "POST")
  const saved = page.waitForResponse(response => response.url().includes("/api/v1/impacts/") && response.request().method() === "GET")
  await page.getByRole("combobox", { name: "Changed component" }).selectOption(graph.edges[0].target)
  await page.getByRole("button", { name: "Run impact analysis" }).click()
  const { result } = await (await analyzed).json()
  const persisted = await (await saved).json()
  await expectLegend(figure(page, "Reach by dependency distance"), { Direct: result.direct, Indirect: result.indirect })
  expect(await chartRows(figure(page, "Risk-score factors")))
    .toEqual(result.factors.map(factor => [factor.label, String(factor.points)]))
  const byDepth = counts(result.affected.map(node => node.distance).sort((a, b) => a - b))
  expect(await chartRows(figure(page, "Propagation depth"))).toEqual([...byDepth].map(pair => pair.map(String)))
  await expect(history.locator(".recharts-line-dot").first()).toBeVisible()
  const scores = await chartRows(history)
  expect(scores.map(row => Number(row[2]))).toEqual(
    [...persisted].sort((a, b) => Date.parse(a.created) - Date.parse(b.created)).map(item => item.result.score),
  )
})

test("incident charts preserve recorded days, missing timestamps and evidence types", async ({ page }) => {
  await demo(page)
  await navigate(page, "Log explorer")
  const events = [
    { timestamp: "2026-12-10T09:04:02Z", level: "ERROR", message: "Inventory record absent", exception: "LookupError", service: "inventory" },
    { timestamp: "2026-12-11T09:04:01Z", level: "ERROR", message: "Inventory record absent", exception: "LookupError", service: "inventory" },
    { level: "ERROR", message: "Inventory record absent", exception: "LookupError", service: "inventory" },
  ]
  await page.getByLabel("Log file").setInputFiles({
    name: "inventory.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(events)),
  })
  await page.getByText("Add a deployment event", { exact: true }).click()
  await page.getByLabel("Deployment time (UTC)").fill("2026-12-10T09:00")
  await page.getByLabel("Deployment label").fill("Inventory release")
  await page.getByRole("button", { name: "Upload and analyze" }).click()
  await expect(page.getByText(/Processed 3 records/)).toBeVisible()
  const pending = page.waitForResponse(response => response.url().includes("/api/v1/incidents/"))
  await page.getByRole("link", { name: "View incidents" }).click()
  const incidents = await (await pending).json()
  await expectLegend(figure(page, "Incident groups by severity"), Object.fromEntries(counts(incidents.map(item => item.severity))))
  await expectLegend(figure(page, "Incident groups by status"), Object.fromEntries(counts(incidents.map(item => item.status))))
  await page.getByRole("button", { name: /LookupError/ }).click()
  const item = incidents.find(row => row.title === "LookupError")
  const errors = figure(page, "Error frequency")
  await expect(errors).toContainText("1 event has no usable timestamp")
  const minutes = item.records.filter(row => row.timestamp).map(row => new Date(row.timestamp).toISOString().slice(0, 16).replace("T", " ")).sort()
  expect(await chartRows(errors)).toEqual([...counts(minutes)].map(([minute, count]) => [minute, String(count)]))
  const services = counts(item.records.filter(row => row.service).map(row => row.service))
  expect(await chartRows(figure(page, "Errors by service"))).toEqual([...services].map(([service, count]) => [service, String(count)]))
  const timeline = figure(page, "Deployment and incident correlation")
  await expect(timeline.locator(".recharts-scatter-symbol").first()).toBeVisible()
  const timelineRows = await chartRows(timeline)
  expect(timelineRows.filter(([label]) => label === "Observed log event")).toHaveLength(minutes.length)
  expect(timelineRows.filter(([label]) => label.startsWith("Supplied deployment"))).toHaveLength(item.deployments.length)
})

test("a new workspace displays empty charts and surfaces overview errors", async ({ page }) => {
  await page.goto("/register")
  await page.getByLabel("Name", { exact: true }).fill("Analytics verification")
  await page.getByLabel("Email").fill("analytics-verification@example.test")
  await page.getByLabel("Password").fill("Analytics-Test-Only-2026!")
  await page.getByRole("button", { name: "Create account" }).click()
  const composition = figure(page, "Component composition")
  await expect(composition).toContainText("No analyzed components in this scope.")
  await expect(composition.locator("svg")).toHaveCount(0)
  await expect(figure(page, "Change risk")).toContainText("No saved change analyses in this scope.")
  await expect(page.getByText("DEMO DATA", { exact: true })).toHaveCount(0)
  await page.route("**/api/v1/overview", route => route.fulfill({ status: 503, json: { detail: "Overview temporarily unavailable" } }))
  await page.reload()
  await expect(page.getByRole("alert").filter({ hasText: "Overview temporarily unavailable" })).toBeVisible()
  await expect(composition).toHaveCount(0)
})
