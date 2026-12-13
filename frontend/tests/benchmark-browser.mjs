import { performance } from "node:perf_hooks"
import { chromium } from "playwright"

const baseURL = process.argv[2] ?? "http://127.0.0.1:8797"
const browser = await chromium.launch()
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, colorScheme: "dark" })
const tab = await context.newPage()
const cdp = await context.newCDPSession(tab)
await cdp.send("Performance.enable")
const nav = tab.getByRole("navigation", { name: "Workspace navigation" })
const counts = {}
tab.on("request", request => {
  const url = new URL(request.url())
  if (request.method() !== "GET" || !url.pathname.startsWith("/api/v1/")) return
  const key = url.pathname.split("/")[3]
  counts[key] = (counts[key] ?? 0) + 1
})

async function timed(operation) {
  const start = performance.now()
  await operation()
  return Math.round(performance.now() - start)
}

async function heapMiB() {
  await cdp.send("HeapProfiler.collectGarbage")
  const { metrics } = await cdp.send("Performance.getMetrics")
  return Number((metrics.find(metric => metric.name === "JSHeapUsedSize").value / 2 ** 20).toFixed(2))
}

const link = name => nav.getByRole("link", { name, exact: true })
const map = tab.getByRole("img", { name: "Graph overview" })
const source = tab.locator(".source-editor .monaco-editor .view-lines")
const initial = {}
try {
  initial.landingReadyMs = await timed(async () => {
    await tab.goto(baseURL)
    await tab.getByRole("group", { name: "Interactive dependency graph" }).locator(".react-flow__node").first().waitFor()
  })
  await tab.waitForTimeout(250)
  initial.landingScriptBytes = await tab.evaluate(() => performance.getEntriesByType("resource")
    .filter(entry => new URL(entry.name).pathname.endsWith(".js"))
    .reduce((total, entry) => total + entry.decodedBodySize, 0))
  initial.overviewReadyMs = await timed(async () => {
    await tab.getByRole("button", { name: "Explore live demo" }).click()
    await tab.locator(".recharts-surface").first().waitFor()
  })
  initial.dependenciesReadyMs = await timed(async () => {
    await tab.locator('.stat-card[href*="scope=symbols"]').click()
    await map.locator("[data-mini-node]").first().waitFor()
  })
  await map.scrollIntoViewIfNeeded()
  await map.press("+")
  await map.press("+")
  const before = await tab.locator(".react-flow__viewport").getAttribute("style")
  const gesture = await map.evaluate(element => new Promise(resolve => {
    const intervals = []
    let last
    function step(now) {
      if (last !== undefined) intervals.push(now - last)
      last = now
      const bounds = element.getBoundingClientRect()
      element.dispatchEvent(new WheelEvent("wheel", {
        clientX: bounds.left + bounds.width * .7, clientY: bounds.top + bounds.height * .6,
        deltaY: intervals.length % 2 ? 20 : -20, cancelable: true,
      }))
      if (intervals.length < 59) requestAnimationFrame(step)
      else resolve(intervals)
    }
    requestAnimationFrame(step)
  }))
  if (await tab.locator(".react-flow__viewport").getAttribute("style") === before) throw Error("Minimap viewport did not move")
  initial.minimapFrameP95Ms = Number(gesture.sort((left, right) => left - right)[56].toFixed(1))
  initial.codeReadyMs = await timed(async () => {
    await link("Code explorer").click()
    await source.waitFor()
  })
  for (let repeat = 0; repeat < 3; repeat++) {
    await link("Architecture Intelligence").click()
    await tab.getByRole("button", { name: "Modules", exact: true }).click()
    await map.locator('[data-mini-node="store.pricing"]').click()
    await tab.getByRole("link", { name: /store\/pricing\.py:/ }).first().click()
    await source.waitFor()
  }
  const requests = { ...counts }
  const openDiff = async () => {
    await link("What-if simulator").click()
    await tab.locator(".monaco-diff-editor .editor.modified .view-lines").waitFor()
    await tab.getByRole("button", { name: "Try sample fix" }).click()
    await tab.locator(".monaco-diff-editor .line-insert").first().waitFor()
  }
  initial.diffReadyMs = await timed(openDiff)
  initial.heapWithDiffMiB = await heapMiB()
  for (let repeat = 0; repeat < 3; repeat++) {
    await link("Help and Support").click()
    await tab.locator(".monaco-diff-editor").waitFor({ state: "detached" })
    if (repeat < 2) await openDiff()
  }
  initial.heapAfterDiffCyclesMiB = await heapMiB()
  console.log(JSON.stringify({ chromium: browser.version(), ...initial, requests }, null, 2))
} finally {
  await browser.close()
}
