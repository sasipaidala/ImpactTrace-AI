import { test, expect } from "@playwright/test"

const toggle = page => page.getByRole("button", { name: /Switch to .* theme/ })
const nav = (page, name) => page.getByRole("navigation", { name: "Workspace navigation" })
  .getByRole("link", { name, exact: true })
const scheme = (page, color) => expect(page.locator("html")).toHaveAttribute("data-theme", color)

async function demo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(nav(page, "Settings")).toBeVisible()
}

test("public screens fit both palettes and resolve stored theme before the app loads", async ({ page }) => {
  const errors = []
  page.on("pageerror", error => errors.push(error.message))
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" })
  for (const route of ["/", "/login", "/register"]) {
    await page.goto(route)
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible()
    for (const colorScheme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme })
      await scheme(page, colorScheme)
      for (const width of [390, 768, 1024, 1440, 1920]) {
        await page.setViewportSize({ width, height: 930 })
        await expect(toggle(page)).toBeInViewport()
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      }
    }
  }
  await toggle(page).press("Enter")
  await scheme(page, "light")
  await expect(toggle(page)).toBeFocused()
  await expect(toggle(page)).toHaveCSS("transition-duration", "0s")
  expect(await page.evaluate(() => localStorage.getItem("impacttrace-theme"))).toBe("light")
  // Withhold the React entry so a late useEffect cannot mask an incorrect initial palette.
  await page.route("**/assets/index-*.js", route => route.abort())
  await page.reload()
  await scheme(page, "light")
  expect(errors).toEqual([])
})

test("saved preferences survive a session refresh and follow system changes when requested", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" })
  await demo(page)
  await nav(page, "Settings").click()
  const preference = page.getByRole("combobox", { name: "Theme" })
  await preference.selectOption("dark")
  await scheme(page, "dark")
  const response = page.waitForResponse(res => res.url().endsWith("/settings") && res.request().method() === "PATCH")
  await page.getByRole("button", { name: "Save preferences" }).click()
  expect((await (await response).json()).preferences.theme).toBe("dark")
  await page.reload()
  await expect(preference).toHaveValue("dark")
  await scheme(page, "dark")
  await preference.selectOption("system")
  await scheme(page, "light")
  await page.emulateMedia({ colorScheme: "dark" })
  await scheme(page, "dark")
  await expect(preference).toHaveValue("system")
})

test("both graphs keep their selection and viewport, and Monaco keeps edits across a theme change", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "no-preference" })
  await demo(page)
  const repository = page.getByRole("combobox", { name: "Select repository" })
  await expect(repository).not.toHaveValue("")
  const initial = await repository.inputValue()
  await nav(page, "Architecture Intelligence").click()
  for (const [view, color] of [["Modules", "light"], ["Symbols", "dark"]]) {
    await page.getByRole("button",{name:view,exact:true}).click()
    const map = page.getByRole("img", { name: "Graph overview" })
    const card = map.locator("[data-mini-node]").first()
    await card.click()
    const id = await card.getAttribute("data-mini-node")
    const node = page.getByRole("button", { name: id, exact: true })
    await expect(node).toHaveAttribute("aria-pressed", "true")
    await map.press("+")
    const viewport = page.locator(".react-flow__viewport")
    const position = await viewport.getAttribute("style")
    const path = page.url()
    const scroll = await page.evaluate(() => scrollY)
    await toggle(page).click()
    await scheme(page, color)
    await expect(node).toHaveAttribute("aria-pressed", "true")
    await expect(card).toHaveClass(/selected/)
    await expect(viewport).toHaveAttribute("style", position)
    expect(page.url()).toBe(path)
    expect(await page.evaluate(() => scrollY)).toBe(scroll)
    expect(await repository.inputValue()).toBe(initial)
  }
  await nav(page, "What-if simulator").click()
  await page.getByRole("button", { name: "Try sample fix" }).click()
  const lines = page.locator(".editor.modified .view-lines")
  const editor = page.locator(".editor.modified .monaco-editor-background").first()
  await expect(lines).toContainText("return round(subtotal")
  const background = await editor.evaluate(el => getComputedStyle(el).backgroundColor)
  await toggle(page).click()
  await scheme(page, "light")
  await expect(editor).not.toHaveCSS("background-color", background)
  await expect(lines).toContainText("return round(subtotal")
  await page.getByRole("button", { name: "Undo", exact: true }).click()
  await expect(lines).toContainText("return subtotal // int(discount)")
})

test("semantic text, focus, control, chart and graph colors meet contrast thresholds", async ({ page }) => {
  await page.goto("/")
  for (const colorScheme of ["dark", "light"]) {
    await page.emulateMedia({ colorScheme })
    await scheme(page, colorScheme)
    const checks = await page.evaluate(() => {
      const css = getComputedStyle(document.documentElement)
      function luminance(name) {
        const hex = css.getPropertyValue("--" + name).trim().slice(1)
        const channels = (hex.length === 3 ? [...hex].map(x => x + x) : hex.match(/../g)).map(pair => {
          const v = parseInt(pair, 16) / 255
          return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4
        })
        return channels[0] * .2126 + channels[1] * .7152 + channels[2] * .0722
      }
      const results = []
      function pair(fg, bg, threshold = 4.5) {
        const [a,b] = [luminance(fg), luminance(bg)].sort((x,y) => y - x)
        results.push({ fg, bg, ratio: (a + .05) / (b + .05), threshold })
      }
      for (const bg of ["surface", "bg", "raised", "selected"]) {
        for (const label of ["text", "muted", "subtle", "brand", "info"]) pair(label, bg)
        pair("focus", bg, 3)
      }
      for (const status of ["success", "danger", "warning"]) pair(status, "surface")
      for (const button of ["action", "action-hover"]) pair("action-text", button)
      for (const role of ["text", "keyword", "string", "comment", "number"]) pair("editor-" + role, "editor-bg")
      for (const kind of ["module", "function", "method", "api", "class", "model"]) pair("node-" + kind, "surface", 3)
      for (const series of ["primary", "secondary", "tertiary", "quaternary", "fifth", "sixth"]) pair("chart-" + series, "surface", 3)
      for (const control of ["control-border", "graph-edge", "graph-active", "minimap-window"]) pair(control, "input", 3)
      return results
    })
    expect(checks.filter(({ratio,threshold}) => !(ratio >= threshold))).toEqual([])
  }
})
