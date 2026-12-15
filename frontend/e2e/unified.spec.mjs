import { test, expect } from "@playwright/test"

const title = "Architecture Intelligence"
const button = (page, name) => page.getByRole("button", { name, exact: true })
const nav = page => page.getByRole("navigation", { name: "Workspace navigation" })
const link = (page, name) => nav(page).getByRole("link", { name, exact: true })
async function demo(page) {
  await page.goto("/")
  const response = page.waitForResponse(r => r.url().includes("/api/v1/architecture/") && r.ok())
  await button(page, "Explore live demo").click()
  return (await response).json()
}
async function aligned(page) {
  const lens = nav(page).locator(".nav-lens")
  await expect(lens).toBeVisible()
  await expect(lens).not.toHaveAttribute("data-moving", "true")
  await expect.poll(() => nav(page).evaluate(el => {
    const glass = el.querySelector(".nav-lens").getBoundingClientRect()
    const active = el.querySelector("[aria-current=page]").getBoundingClientRect()
    return Math.max(Math.abs(glass.top - active.top), Math.abs(glass.height - active.height))
  })).toBeLessThan(2)
}

test("legacy dependency links preserve revision, mode, selected node and history", async ({ page }) => {
  const { snapshot } = await demo(page)
  const query = new URLSearchParams({ node: "store.services.checkout", snapshot: snapshot.id })
  await page.goto("/app/dependencies?" + query + "#source")
  await expect(page).toHaveURL(/\/app\/architecture\?.+scope=symbols&layout=grid#source$/)
  expect(new URL(page.url()).searchParams.get("snapshot")).toBe(snapshot.id)
  await expect(link(page, title)).toHaveAttribute("aria-current", "page")
  await expect(link(page, "Dependencies")).toHaveCount(0)
  await expect(page.locator(".evidence-summary strong")).toHaveText("store.services.checkout")
  await expect(button(page,"Grid")).toHaveAttribute("aria-pressed","true")
  await page.locator(".compact-details summary").filter({ hasText: "Indirect dependencies" }).click()
  await expect(page.locator(".path-link").first()).toContainText("store.validation.validate_discount")
  await button(page, "Hierarchy").click()
  await page.getByLabel("Find components").fill("pricing")
  await page.getByLabel("Component type").selectOption("function")
  await page.getByLabel("Relationship type").selectOption("calls")
  const id = "store.pricing.discounted_total"
  await page.locator('[data-mini-node="' + id + '"]').click()
  await expect(page.locator(".evidence-summary strong")).toHaveText(id)
  await page.getByRole("link", { name: "Analyze impact" }).click()
  await expect(page).toHaveURL(/impact\?component=store.pricing.discounted_total&snapshot=/)
  await page.goBack()
  await expect(page.getByLabel("Graph layout")).toHaveValue("hierarchy")
  await expect(page.getByLabel("Find components")).toHaveValue("pricing")
  await expect(page.getByLabel("Relationship type")).toHaveValue("calls")
  await expect(page.getByLabel("Component type")).toHaveValue("function")
  await expect(page.locator(".evidence-summary strong")).toHaveText(id)
  await page.goBack()
  await expect(page).toHaveURL(/\/app$/)
  // Allow the previous document to finish rotating its refresh cookie before leaving it.
  await expect(page.getByRole("heading",{name:"Engineering overview"})).toBeVisible()
  await page.goForward()
  await expect(link(page,title)).toHaveAttribute("aria-current","page")
  await page.goto("/app/dependencies?snapshot=not-owned")
  await expect(page.getByText("Snapshot unavailable")).toBeVisible()
  await expect(page.locator(".evidence-summary")).toHaveCount(0)
})

test("revision-pinned workspaces never substitute a different snapshot", async ({ page }) => {
  const {snapshot} = await demo(page)
  for (const route of ["/app", "/app/code", "/app/impact", "/app/health", "/app/reports", "/app/assistant"]) {
    await page.goto(route + "?snapshot=unavailable")
    await expect(page.getByText("Snapshot unavailable")).toBeVisible()
    await expect(page.getByLabel("Select snapshot revision")).toHaveValue("")
  }

  await page.getByLabel("Select snapshot revision").selectOption(snapshot.id)
  await expect(page.getByRole("heading", {name: "Engineering assistant"})).toBeVisible()
  await expect(page.getByLabel("Select snapshot revision")).toHaveValue(snapshot.id)
  expect(new URL(page.url()).searchParams.has("snapshot")).toBe(false)
})

test("all three graph modes and both layouts retain real miniature cards and links", async ({ page }) => {
  const data = await demo(page)
  await link(page,title).click()
  const map = page.getByRole("img", { name:"Graph overview" })
  let reloads = 0
  page.on("request", req => { if (req.url().includes("/api/v1/architecture/")) reloads++ })
  for (const mode of ["Modules","Symbols","API map"]) {
    await button(page, mode).click()
    for (const layout of ["Grid","Hierarchy"]) {
      await button(page, layout).click()
      await expect(map).toBeVisible()
      const canvas = page.locator(".react-flow__node")
      await expect(canvas.first()).toBeVisible()
      const cards = map.locator("[data-mini-node]")
      await expect(cards).toHaveCount(await canvas.count())
      await expect(map.locator(".trace-minimap-link")).toHaveCount(await page.locator(".react-flow__edge-path").count())
      const ids = await cards.evaluateAll(nodes => nodes.map(n => n.dataset.miniNode))
      expect(ids.every(id => data.nodes.some(n => n.id === id))).toBeTruthy()
      if (mode === "API map") {
        const api = data.nodes.filter(n => n.kind === "api").map(n => n.id)
        const expected = data.edges.filter(e => api.includes(e.source) || api.includes(e.target))
        expect(expected.length).toBeGreaterThan(0)
        await expect(map.locator(".trace-minimap-link")).toHaveCount(expected.length)
        await map.locator('[data-mini-node="' + api[0] + '"]').click()
        await expect(page.locator(".relation-proof").first()).toContainText("Inferred")
        await expect(page.locator(".evidence-summary strong")).toHaveText(api[0])
      }
      await map.press("+")
      await button(page,"Collapse minimap").click()
      await expect(map).toBeHidden()
      await button(page,"Expand minimap").click()
      await expect(map).toBeVisible()
    }
  }
  const selected = await page.locator(".evidence-summary strong").textContent()
  await button(page,"Symbols").click()
  await expect(page.locator(".evidence-summary strong")).toHaveText(selected)
  await page.getByLabel("Relationship type").selectOption("calls")
  await expect(map.locator(".trace-minimap-link")).toHaveCount(data.edges.filter(e=>e.kind==="calls").length)
  await page.getByRole("link",{name:"Ask assistant",exact:true}).click()
  await expect(page.getByLabel("Your question")).toHaveValue("Explain " + selected)
  expect(reloads).toBe(0)
})

test("both snapshot report choices generate and download real PDFs", async ({ page }) => {
  const { snapshot } = await demo(page)
  for (const [kind, label] of [["architecture","Architecture report"],["dependencies","Dependency report"]]) {
    await link(page,title).click()
    await button(page,"Export report").press("Enter")
    await page.getByRole("dialog").getByRole("link",{name:label}).click()
    await expect(page.getByLabel("Report type")).toHaveValue(kind)
    expect(new URL(page.url()).searchParams.get("snapshot")).toBe(snapshot.id)
    await button(page,"Generate report").click()
    const download = page.waitForEvent("download")
    await button(page,"Download PDF").click()
    const pdf = await download
    expect(await pdf.failure()).toBeNull()
    expect(pdf.suggestedFilename()).toMatch(/\.pdf$/)
    await button(page,"Close dialog").click()
  }
})

test("one optical lens follows navigation, compact mode, keyboard focus and search", async ({page}) => {
  await page.setViewportSize({width:1440,height:590})
  await demo(page)
  await aligned(page)
  await expect(nav(page).locator(".nav-lens")).toHaveCSS("pointer-events","none")
  await expect(link(page,"Administration")).toHaveCount(0)
  await link(page,"Repositories").press("Enter")
  await expect(link(page,"Repositories")).toHaveAttribute("aria-current","page")
  await aligned(page)
  await button(page,"Collapse sidebar").press("Enter")
  await link(page,"Help and Support").press("Enter")
  await expect(link(page,"Help and Support")).toBeInViewport()
  await aligned(page)
  await button(page,"Expand sidebar").click()
  await page.keyboard.press("Control+k")
  await page.getByLabel("Search pages and symbols").fill("dependency explorer")
  await button(page,title).press("Enter")
  await expect(button(page,"Symbols")).toHaveAttribute("aria-pressed","true")
  await aligned(page)
  await page.goto("/app/admin")
  await expect(page.getByText("Page unavailable")).toBeVisible()
  await expect(nav(page).locator(".nav-lens")).toBeHidden()
})

test("mobile touch drawer aligns immediately with reduced motion in both palettes", async ({browser},info)=>{
  const page=await browser.newPage({baseURL:info.project.use.baseURL, viewport:{width:390,height:668},hasTouch:true,reducedMotion:"reduce"})
  try {
    await demo(page)
    for (const colorScheme of ["dark","light"]) {
      await page.emulateMedia({colorScheme})
      await button(page,"Open navigation").tap()
      await aligned(page)
      await link(page,title).tap()
      await expect(button(page,"Open navigation")).toHaveAttribute("aria-expanded","false")
      await button(page,"Open navigation").tap()
      await aligned(page)
      await link(page,"Settings").tap()
      await expect(page.getByRole("heading",{name:"Settings",exact:true})).toBeVisible()
      await expect(page.locator("html")).toHaveAttribute("data-theme",colorScheme)
    }
  } finally { await page.close() }
})
