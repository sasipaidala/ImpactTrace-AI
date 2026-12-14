import { test, expect } from "@playwright/test"

const ID = "a".repeat(32)
const CODE = "730491"
const input = page => page.getByRole("textbox", { name: "6-digit verification code" })
const tiles = page => page.locator(".optical-otp-tile")
const verified = page => page.getByRole("heading", { name: "Email verified" })

function challenge(overrides = {}) {
  const stamp = Math.floor(Date.now() / 1000)
  return {verification_required: true, challenge_id: ID, delivery: "accepted", server_time: stamp,
    expires_at: stamp + 300, flow_expires_at: stamp + 900, resend_at: stamp + 60, resends_left: 3, ...overrides}
}

async function begin(page, value = challenge()) {
  await page.route("**/api/v1/auth/register", route => route.fulfill({status: 202, json: value}))
  await page.goto("/register")
  await page.getByRole("textbox", {name: "Name"}).fill("OTP fixture")
  await page.getByRole("textbox", {name: "Email"}).fill("fixture@example.test")
  await page.getByLabel("Password", {exact: true}).fill("Local test passphrase 62")
  await page.getByRole("button", {name: "Create account"}).click()
  await expect(page.getByRole("heading", {name: "Verify your email"})).toBeVisible()
}

test("six optical tiles, paste, pending server response and verified fusion", async ({page, context}) => {
  await page.emulateMedia({ colorScheme: "dark" })
  await begin(page)
  await expect(tiles(page)).toHaveCount(6)
  await expect(input(page)).toHaveAttribute("autocomplete", "one-time-code")
  await expect(input(page)).toHaveAttribute("inputmode", "numeric")
  await expect(input(page)).toBeFocused()
  await expect(page.getByRole("button", {name: /Resend in/})).toBeDisabled()
  await context.grantPermissions(["clipboard-read", "clipboard-write"])
  await page.evaluate(async value => navigator.clipboard.writeText(value), "730 491")
  await input(page).press("Control+v")
  await expect(input(page)).toHaveValue(CODE)
  await input(page).press("Backspace")
  await expect(input(page)).toHaveValue("73049")
  await input(page).press("1")
  await expect(tiles(page).last()).toHaveText("1")
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/otp-dark.png"})
  let reply
  const wait = new Promise(resolve => { reply = resolve })
  let count = 0
  await page.route("**/api/v1/auth/register/verify", async route => {
    count++
    expect(route.request().postDataJSON()).toEqual({challenge_id: ID, code: CODE})
    await wait
    await route.fulfill({status: 200, json: {verified: true}})
  })
  await input(page).press("Enter")
  await expect(page.getByText("Checking your code.")).toBeVisible()
  await expect(verified(page)).toHaveCount(0)
  await expect(tiles(page)).toHaveCount(6)
  await expect(page.getByRole("button", {name: "Verify email"})).toBeDisabled()
  await input(page).press("Enter")
  expect(count).toBe(1)
  reply()
  await expect(verified(page)).toBeVisible()
  await expect(page.locator(".optical-otp[data-state=verified]")).toBeVisible()
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/otp-verified.png", animations: "disabled"})
  await page.getByRole("link", {name: "Continue to sign in"}).click()
  await expect(page.getByRole("heading", {name: "Sign in to ImpactTrace"})).toBeVisible()
})

test("incorrect code and network failure cannot render success", async ({page}) => {
  await begin(page)
  let calls = 0
  await page.route("**/api/v1/auth/register/verify", route => {
    calls++
    return calls === 1 ? route.fulfill({status: 422, json: {detail: "That verification code is incorrect."}}) :
      route.abort("failed")
  })
  await input(page).fill(CODE)
  await page.getByRole("button", {name: "Verify email"}).click()
  await expect(page.getByText("That verification code is incorrect.")).toBeVisible()
  await expect(input(page)).toHaveAttribute("aria-invalid", "true")
  await expect(page.locator(".optical-otp[data-state=invalid]")).toBeVisible()
  await input(page).fill("730492")
  await page.getByRole("button", {name: "Verify email"}).click()
  await expect(page.getByText(/The backend could not be reached/)).toBeVisible()
  await expect(verified(page)).toHaveCount(0)
  await expect(tiles(page)).toHaveCount(6)
})

test("expired code, server resend cooldown, mobile light glass and reduced motion", async ({page}) => {
  await page.setViewportSize({width: 360, height: 740})
  await page.emulateMedia({colorScheme: "light", reducedMotion: "reduce"})
  await begin(page, challenge({expires_at: 1, resend_at: 1}))
  await expect(page.getByText(/This code has expired/)).toBeVisible()
  await expect(page.getByRole("button", {name: "Verify email"})).toBeDisabled()
  await page.route("**/api/v1/auth/register/resend", route => route.fulfill({status: 202, json: challenge({resends_left: 2})}))
  await page.getByRole("button", {name: "Resend code"}).click()
  await expect(page.getByRole("button", {name: /Resend in/})).toBeDisabled()
  await expect(input(page)).toHaveValue("")
  await input(page).fill(CODE)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/otp-light.png"})
  await page.route("**/api/v1/auth/register/verify", route => route.fulfill({status: 200, json: {verified: true}}))
  await page.getByRole("button", {name: "Verify email"}).click()
  await expect(verified(page)).toBeVisible()
  expect(await page.locator(".optical-otp-capsule").evaluate(node => getComputedStyle(node).animationName)).toBe("none")
})
