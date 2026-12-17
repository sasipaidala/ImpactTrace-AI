import { expect, test } from "@playwright/test"

const widths = [390, 768, 1024, 1440, 1920]
const routes = [
  ["/app", "Engineering overview"], ["/app/repositories", "Repositories"], ["/app/history", "Analysis history"],
  ["/app/architecture", "Architecture Intelligence"], ["/app/dependencies", "Architecture Intelligence"],
  ["/app/code", "Code explorer"], ["/app/impact", "Impact analysis"], ["/app/simulator", "What-if simulator"],
  ["/app/health", "Repository Health"], ["/app/pull-requests", "Pull request analyzer"], ["/app/incidents", "Incident investigation"],
  ["/app/logs", "Log explorer"], ["/app/assistant", "Engineering assistant"],
  ["/app/reports", "Engineering reports"], ["/app/settings", "Settings"], ["/app/help", "Help and documentation"],
]

async function demo(page) {
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
}

async function fits(page, width) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
}

async function textContrast(page) {
  return page.evaluate(() => {
    const styles = getComputedStyle(document.documentElement)
    function luminance(name) {
      const value = styles.getPropertyValue(name).trim().slice(1)
      const hex = value.length === 3 ? Array.from(value, digit => digit + digit).join("") : value
      const [r, g, b] = hex.match(/../g).map(pair => {
        const channel = Number.parseInt(pair, 16) / 255
        return channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4
      })
      return .2126 * r + .7152 * g + .0722 * b
    }
    return [["--text", "--surface"], ["--muted", "--surface"], ["--action-text", "--action"]].map(pair => {
      const values = pair.map(luminance)
      return (Math.max(...values) + .05) / (Math.min(...values) + .05)
    })
  })
}

test("the public preview shows demo evidence and keeps navigation available across widths", async ({ page }) => {
  await page.goto("/")
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeAttached()
  await page.keyboard.press("Tab")
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("main")).toBeFocused()
  const product = page.getByRole("navigation", { name: "Product" })
  for (const [index, width] of widths.entries()) {
    const scheme = index % 2 ? "light" : "dark"
    await page.setViewportSize({ width, height: 940 })
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: "reduce" })
    await expect(page.locator("html")).toHaveAttribute("data-theme", scheme)
    expect(Math.min(...await textContrast(page))).toBeGreaterThanOrEqual(4.5)
    await expect(product.getByRole("link", { name: "Workflow" })).toBeVisible()
    await expect(page.locator(".preview-top")).toContainText(/Demo data/i)
    await fits(page, width)
  }
  if (process.env.IMPACTTRACE_CAPTURE) await page.screenshot({path: "test-results/visual-review/landing-dark.png"})
  await page.getByRole("button", { name: "Incident", exact: true }).click()
  await expect(page.locator(".preview-finding")).toContainText("store/pricing.py:8")
  await page.getByRole("button", { name: "Change impact", exact: true }).click()
  await expect(page.locator(".preview-finding")).toContainText(/reaches \d+ components/)
})

test("workspace routes fit the requested widths with local assets and API data", async ({ page }) => {
  test.setTimeout(120_000)
  await page.emulateMedia({ reducedMotion: "reduce" })
  const errors = []
  const failed = []
  page.on("pageerror", error => errors.push(error.message))
  page.on("console", entry => {
    if (entry.type() === "error" && !entry.location().url.endsWith("/auth/refresh")) errors.push(entry.text())
  })
  page.on("requestfailed", request => {
    if (request.failure()?.errorText !== "net::ERR_ABORTED") failed.push(new URL(request.url()).pathname)
  })
  page.on("response", response => {
    if (response.status() >= 400 && !(response.status() === 401 && response.url().endsWith("/auth/refresh"))) {
      failed.push(`${response.status()} ${new URL(response.url()).pathname}`)
    }
  })
  await demo(page)
  for (const colorScheme of ["dark", "light"]) for (const width of widths) {
    await page.setViewportSize({ width, height: 950 })
    await page.emulateMedia({ colorScheme })
    await expect(page.locator("html")).toHaveAttribute("data-theme", colorScheme)
    for (const [url, heading] of routes) {
      await test.step(`${heading} in ${colorScheme} at ${width}px`, async () => {
        await page.evaluate(path => {
          history.pushState(null, "", path)
          window.dispatchEvent(new PopStateEvent("popstate"))
        }, url)
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible()
        await fits(page, width)
        if (url === "/app/architecture") await expect(page.locator(".trace-minimap")).toHaveCSS("width", width <= 768 ? "232px" : "320px")
        if (process.env.IMPACTTRACE_CAPTURE && ((colorScheme === "dark" && width === 1440) ||
            (colorScheme === "light" && width === 390))) {
          const name = url.split("/").pop()
          await page.screenshot({path: "test-results/visual-review/" + name + "-" + colorScheme + ".png"})
        }
      })
    }
  }
  expect(errors).toEqual([])
  expect(failed).toEqual([])
})

test("registration, repository validation and ZIP progress remain usable by keyboard", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/register")
  const create = page.getByRole("button", { name: "Create account" })
  const name = page.getByRole("textbox", { name: "Name", exact: true })
  const email = page.getByRole("textbox", { name: "Email", exact: true })
  const address = `phase6-${Date.now()}@example.test`
  await create.press("Enter")
  await expect(name).toBeFocused()
  await expect(name).toHaveAccessibleDescription("Enter your name.")
  await name.fill("UI verification")
  await email.fill("invalid")
  await create.press("Enter")
  await expect(email).toHaveAccessibleDescription("Enter a valid email address.")
  await email.fill(address)
  const password = page.getByLabel("Password", { exact: true })
  await password.fill("Local test passphrase 42")
  await page.getByRole("button", { name: "Show characters" }).press("Enter")
  await expect(password).toHaveAttribute("type", "text")
  await page.getByRole("button", { name: "Hide characters" }).press("Enter")
  await expect(password).toHaveAttribute("type", "password")
  await create.press("Enter")
  await page.getByRole("link", { name: "Connect a repository", exact: true }).click()
  const start = page.getByRole("button", { name: "Start analysis" })
  await start.press("Enter")
  const url = page.getByRole("textbox", { name: "GitHub repository URL" })
  await expect(url).toBeFocused()
  await expect(url).toHaveAttribute("aria-invalid", "true")
  await page.getByRole("button", { name: "ZIP upload" }).press("Enter")
  const zip = page.getByLabel("Source project ZIP")
  await zip.setInputFiles({ name: "wrong.txt", mimeType: "text/plain", buffer: Buffer.from("example") })
  await expect(zip).toHaveAccessibleDescription("Choose a .zip archive.")
  // ZIP containing one calculator.py source file for static analysis.
  const archive = "UEsDBBQAAAAAAAAAIQCwIXreKAAAACgAAAANAAAAY2FsY3VsYXRvci5weWRlZiB0b3RhbChpdGVtcyk6CiAgICByZXR1cm4gc3VtKGl0ZW1zKQpQSwECFAAUAAAAAAAAACEAsCF63igAAAAoAAAADQAAAAAAAAAAAAAAgAEAAAAAY2FsY3VsYXRvci5weVBLBQYAAAAAAQABADsAAABTAAAAAAA="
  await zip.setInputFiles({ name: "calculator.zip", mimeType: "application/zip", buffer: Buffer.from(archive, "base64") })
  await expect(zip).toHaveAccessibleDescription("Ready to upload")
  await start.press("Enter")
  await expect(page.getByRole("progressbar", { name: "Analysis progress" })).toHaveAttribute("value", "100", { timeout: 15_000 })
  await page.getByRole("button", { name: "Open latest snapshot" }).press("Enter")
  await expect(page.getByRole("button", { name: "calculator", exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Profile menu" }).press("Enter")
  await page.getByRole("button", { name: "Sign out", exact: true }).press("Enter")
  await page.getByRole("link", { name: "Sign in", exact: true }).click()
  await email.fill(address)
  await password.fill("Local test passphrase 42")
  await page.getByRole("button", { name: "Sign in", exact: true }).press("Enter")
  await expect(page.getByRole("combobox", { name: "Select repository" })).toContainText("calculator")
})

test("command search restores focus and resolved system theme updates the toggle", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" })
  await demo(page)
  const trigger = page.getByRole("button", { name: "Global search" })
  await trigger.press("Enter")
  const dialog = page.getByRole("dialog", { name: "Search workspace" })
  const search = dialog.getByRole("textbox", { name: "Search pages and symbols" })
  await expect(search).toBeFocused()
  await search.press("ArrowDown")
  const first = dialog.getByRole("button", { name: "Overview", exact: true })
  await expect(first).toBeFocused()
  await page.keyboard.press("ArrowDown")
  await expect(dialog.getByRole("button", { name: "Repositories", exact: true })).toBeFocused()
  await page.keyboard.press("Escape")
  await expect(trigger).toBeFocused()
  await expect(page.getByRole("button", { name: "Switch to light theme" })).toBeVisible()
  await page.emulateMedia({ colorScheme: "light" })
  await expect(page.getByRole("button", { name: "Switch to dark theme" })).toBeVisible()
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light")
})

test("simulation graph evidence keeps the analyzed revision and the assistant labels local results", async ({ page }) => {
  await demo(page)
  const nav = page.getByRole("navigation", { name: "Workspace navigation" })
  await nav.getByRole("link", { name: "What-if simulator" }).click()
  await page.getByRole("button", { name: "Try sample fix" }).click()
  const analysis = page.waitForResponse(response =>
    response.request().method() === "POST" && new URL(response.url()).pathname.startsWith("/api/v1/simulations/"))
  await page.getByRole("button", { name: "Analyze proposed change" }).click()
  expect((await analysis).ok()).toBe(true)
  const propagation = page.getByRole("group", { name: "Interactive dependency graph" })
  await expect(propagation).toBeVisible()
  await expect(propagation.locator(".trace-minimap")).toHaveCount(0)
  const candidate = propagation.getByRole("button", { name: "store.services.checkout", exact: true })
  await candidate.press("Enter")
  await expect(page).toHaveURL(/\/app\/architecture\?node=store\.services\.checkout&snapshot=/)
  await expect(page.locator(".evidence-summary strong")).toHaveText("store.services.checkout")

  await nav.getByRole("link", { name: "AI assistant" }).click()
  await page.getByRole("button", { name: "Which components depend on pricing?" }).click()
  await page.getByRole("button", { name: "Ask assistant" }).click()
  await expect(page.getByText("Local evidence", { exact: true })).toBeVisible()
  await expect(page.getByRole("heading", { name: "Source references" })).toBeVisible()
})

test("assistant distinguishes a Gemini observation and requires fresh opt-in", async ({ page }) => {
  await page.route("**/api/v1/ai-access", route => route.fulfill({ json: { status: "ready" } }))
  await demo(page)
  const nav = page.getByRole("navigation", { name: "Workspace navigation" })
  await nav.getByRole("link", { name: "AI assistant" }).click()
  await page.getByRole("button", { name: "Which components depend on pricing?" }).click()

  const requests = []
  await page.route("**/api/v1/assistant/*", async route => {
    const { external } = route.request().postDataJSON()
    requests.push(external)
    if (!external) return route.continue()
    const response = await route.fetch()
    const local = await response.json()
    await route.fulfill({ response, json: { ...local, semantic: {
      status: "complete", topic: "architecture", requested_model: "gemini-3.1-flash-lite",
      observations: [{ category: "architecture", priority: "low", status: "hypothesis",
        finding: "Fixture observation", recommendation: "Verify behavior", validation: "Run a test", evidence_ids: [] }],
    } } })
  })

  const optIn = page.getByRole("checkbox", { name: /Let Gemini analyze/ })
  await expect(optIn).not.toBeChecked()
  await optIn.check()
  await page.getByRole("button", { name: "Ask assistant" }).click()
  await expect(page.getByRole("heading", { name: "Gemini observations" })).toBeVisible()
  await expect(page.getByText("Fixture observation")).toBeVisible()
  await expect(page.getByRole("heading", { name: "Source references" })).toBeVisible()
  await expect(optIn).not.toBeChecked()
  await page.getByRole("button", { name: "Ask assistant" }).click()
  await expect(page.getByText("Local evidence", { exact: true })).toBeVisible()
  expect(requests).toEqual([true, false])
})

test("Gemini privacy requires separate attestations, supports cancellation and revocation", async ({ page }) => {
  let consented = false
  let writes = 0
  const version = "fixture-v1"
  await page.route("**/api/v1/ai-access", async route => {
    const method = route.request().method()
    if (method === "POST") {
      expect(route.request().postDataJSON()).toEqual({ version, adult: true, professional: true, consent: true })
      consented = true
      writes++
    } else if (method === "DELETE") {
      consented = false
      writes++
    }
    await route.fulfill({ json: { consented, version, status: consented ? "ready" : "consent",
      notice: consented ? "Gemini is available" : "Consent required" } })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/register")
  await page.getByRole("textbox", { name: "Name", exact: true }).fill("Consent fixture")
  await page.getByRole("textbox", { name: "Email", exact: true }).fill("consent-browser@example.test")
  await page.getByLabel("Password", { exact: true }).fill("Local test passphrase 42")
  await page.getByRole("button", { name: "Create account", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  await page.goto("/app/settings")
  await page.getByRole("button", { name: "Review and confirm eligibility" }).click()
  await expect(page.getByLabel("I am at least 18 years old.")).not.toBeChecked()
  await page.getByLabel("I am at least 18 years old.").check()
  await page.getByRole("button", { name: "Cancel", exact: true }).click()
  expect(writes).toBe(0)
  await page.getByRole("button", { name: "Review and confirm eligibility" }).click()
  await expect(page.getByLabel("I am at least 18 years old.")).not.toBeChecked()
  await page.getByLabel("I am at least 18 years old.").check()
  await page.getByLabel(/professional or business/).check()
  await page.getByLabel(/described processing/).check()
  await page.getByRole("button", { name: "Confirm Gemini consent" }).click()
  await expect(page.getByText("Gemini is available", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Revoke Gemini consent" }).click()
  await expect(page.getByText("Consent required", { exact: true })).toBeVisible()
  expect(writes).toBe(2)
  await fits(page, 390)
})
