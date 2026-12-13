import { expect, test } from "@playwright/test"

test("page entry animates and desktop navigation works with regular and reduced motion", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.emulateMedia({ reducedMotion: "no-preference" })
  await page.goto("/")
  await page.getByRole("button", { name: "Explore live demo" }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  const nav = page.getByRole("navigation", { name: "Workspace navigation" })

  await page.evaluate(() => {
    // Inspect the incoming page's first inline animation value without a timing-dependent read.
    window.pageEntryOpacity = []
    new MutationObserver(records => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node instanceof HTMLElement && node.matches(".workspace-page")) {
            window.pageEntryOpacity.push(Number(node.style.opacity || "1"))
          }
        }
      }
    }).observe(document.querySelector(".workspace-content"), { childList: true })
  })
  await nav.getByRole("link", { name: "Help and Support", exact: true }).click()
  await expect.poll(() => page.evaluate(() => window.pageEntryOpacity.at(-1))).toBeLessThan(1)
  await expect(page.locator(".workspace-page")).toHaveCSS("opacity", "1")

  const sidebar = page.locator("#workspace-sidebar")
  await page.getByRole("button", { name: "Collapse sidebar" }).press("Enter")
  await expect(sidebar).toHaveCSS("width", "65px")
  const expand = page.getByRole("button", { name: "Expand sidebar" })
  await expect(expand).toBeFocused()
  await expand.press("Space")
  await expect(sidebar).toHaveCSS("width", "218px")

  const profile = page.getByRole("button", { name: "Profile menu" })
  await profile.press("Enter")
  await expect(page.locator(".profile-menu").getByRole("link", { name: "Settings" })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(profile).toHaveAttribute("aria-expanded", "false")
  await expect(profile).toBeFocused()

  const notifications = page.getByRole("button", { name: "Notifications" })
  await notifications.press("Enter")
  await expect(page.getByRole("dialog", { name: "Analysis notifications" })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(notifications).toBeFocused()

  await page.emulateMedia({ reducedMotion: "reduce" })
  await nav.getByRole("link", { name: "Overview", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Engineering overview" })).toBeVisible()
  await expect.poll(() => page.evaluate(() => window.pageEntryOpacity.at(-1))).toBe(1)
  await expect(page.locator(".workspace-page")).toHaveCSS("opacity", "1")
})

test("touch drawer and disclosure retain keyboard accessibility with reduced motion", async ({ browser }, testInfo) => {
  const page = await browser.newPage({
    baseURL: testInfo.project.use.baseURL,
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
    reducedMotion: "reduce", colorScheme: "dark",
  })
  try {
    await page.goto("/")
    await page.getByRole("button", { name: "Explore live demo" }).tap()
    const drawer = page.locator("#workspace-sidebar")
    const open = page.getByRole("button", { name: "Open navigation" })
    await expect(drawer).toHaveAttribute("inert", "")
    await open.tap()
    await expect(open).toHaveAttribute("aria-expanded", "true")
    await expect(page.getByRole("button", { name: "Close navigation", exact: true })).toBeFocused()
    await page.keyboard.press("Escape")
    await expect(open).toBeFocused()
    await expect(drawer).toHaveAttribute("inert", "")

    await open.tap()
    await page.getByRole("navigation", { name: "Workspace navigation" })
      .getByRole("link", { name: "Log explorer" }).tap()
    await expect(open).toHaveAttribute("aria-expanded", "false")
    await page.locator("summary").filter({ hasText: "Add a deployment event" }).press("Enter")
    await expect(page.getByLabel("Deployment time (UTC)")).toBeVisible()
    await expect(page.locator(".workspace-page")).toHaveCSS("opacity", "1")
  } finally {
    await page.close()
  }
})
