import { test, expect } from "@playwright/test"

test("landing dependency playback uses the 2D graph and supports keyboard and reduced motion", async ({page}) => {
  await page.setViewportSize({width: 1440, height: 900})
  await page.goto("/")
  await page.locator("#ripple").scrollIntoViewIfNeeded()
  const ripple = page.locator("#ripple")
  await expect(ripple.locator(".react-flow")).toBeVisible()
  await expect(ripple.locator("canvas")).toHaveCount(0)
  await ripple.getByRole("button", {name: "Play ripple"}).press("Enter")
  await expect(ripple.getByRole("button", {name: "Pause ripple"})).toBeVisible()
  await ripple.getByRole("button", {name: "Pause ripple"}).click()
  await ripple.getByRole("button", {name: "Resume ripple"}).click()
  await expect(ripple.getByRole("button", {name: "Replay ripple"})).toBeVisible()
  await expect(ripple.locator(".wave-results")).toContainText("2 potential dependents")
  await page.emulateMedia({reducedMotion: "reduce", colorScheme: "light"})
  await page.setViewportSize({width: 390, height: 844})
  await ripple.getByLabel("Illustrative component").selectOption("Gateway")
  await expect(ripple.getByRole("button", {name: "Play ripple"})).toHaveCount(0)
  await ripple.getByRole("button", {name: "Instant results"}).click()
  await expect(ripple.locator(".wave-results")).toContainText("1 potential dependent")
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test("Repository Health exposes real demo static findings and honest provider limitations", async ({page}) => {
  await page.goto("/")
  await page.getByRole("button", {name: "Explore live demo", exact: true}).click()
  await page.getByRole("navigation", {name: "Workspace navigation"}).getByRole("link", {name: "Repository Health"}).click()
  await expect(page.getByRole("heading", {name: "Repository Health"})).toBeVisible()
  await expect(page.getByText("Test coverage unavailable.")).toBeVisible()
  await expect(page.getByRole("button", {name: "Verify GitHub revision"})).toHaveCount(0)
  await page.getByRole("button", {name: "Gemini Intelligence", exact: true}).click()
  await expect(page.getByText(/Local evidence mode\. Gemini is disabled/)).toBeVisible()
})

test("Contextual architecture explanation sends an explicit request and displays its cited serving model", async ({page}) => {
  const requests = []
  await page.route("**/api/v1/ai-access", route => route.fulfill({json: {status: "ready", notice: "Fixture"}}))
  await page.route("**/api/v1/repository-health/*", route => {
    if (route.request().method() !== "POST") return route.continue()
    const request = route.request().postDataJSON()
    requests.push(request)
    return route.fulfill({json: {
      status: "complete", topic: "architecture", serving_model: "gemini-3.1-flash-lite",
      requested_model: "gemini-3.1-flash-lite", verified_at: "2026-12-22T00:00:00Z",
      observations: [{category: "architecture", priority: "low", status: "hypothesis", finding: "Static fixture observation",
        recommendation: "Review the module boundary.", validation: "Test the recorded route.", evidence_ids: ["E1"]}],
      evidence: {E1: {label: "Recorded endpoint", path: "store/api.py", line: 4}},
    }})
  })
  await page.goto("/")
  await page.getByRole("button", {name: "Explore live demo", exact: true}).click()
  await page.getByRole("navigation", {name: "Workspace navigation"}).getByRole("link", {name: "Architecture Intelligence"}).click()
  await page.getByText("Explain architecture", {exact: true}).click()
  const run = page.getByRole("button", {name: "Explain architecture with Gemini", exact: true})
  await expect(run).toBeEnabled()
  expect(requests).toHaveLength(0)
  await run.click()
  await expect(page.getByText("Static fixture observation", {exact: true})).toBeVisible()
  await expect(page.getByText(/Serving model gemini-3\.1-flash-lite/)).toBeVisible()
  const observation = page.locator(".inline-finding").filter({hasText: "Static fixture observation"})
  await expect(observation.getByRole("link", {name: /store\/api\.py:4/})).toHaveAttribute("href", /snapshot=/)
  expect(requests).toEqual([{stage: "semantic", context: {area: "architecture"}, external: true, regenerate: false}])
})
