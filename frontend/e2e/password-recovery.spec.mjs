import { test, expect } from "@playwright/test"

const id = "a".repeat(32)
const code = "730491"
const grant = "T".repeat(43)
const password = "Recovery fixture passphrase"
const input = page => page.getByRole("textbox", { name: "6-digit verification code" })

function challenge(offset = 60) {
  const now = Math.floor(Date.now() / 1000)
  return {verification_required: true, challenge_id: id, server_time: now, expires_at: now + 300,
    flow_expires_at: now + 900, resend_at: now + offset, resends_left: 3}
}

async function start(page, response = challenge()) {
  await page.route("**/api/v1/auth/recovery/start", route => {
    expect(route.request().postDataJSON()).toEqual({email: "fixture@example.test"})
    return route.fulfill({status: 202, json: response})
  })
  await page.goto("/login")
  await page.getByRole("link", {name: "Forgot password?"}).click()
  await page.getByRole("textbox", {name: "Email"}).fill("fixture@example.test")
  await page.getByRole("button", {name: "Request recovery code"}).click()
  await expect(input(page)).toBeFocused()
}

test("recovery only fuses and confirms after each server response", async ({page, context}) => {
  await page.emulateMedia({colorScheme: "dark"})
  await start(page)
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/recovery-dark.png"})
  await expect(page.locator(".optical-otp-tile")).toHaveCount(6)
  await context.grantPermissions(["clipboard-read", "clipboard-write"])
  await page.evaluate(value => navigator.clipboard.writeText(value), "730 491")
  await input(page).press("Control+v")
  await expect(input(page)).toHaveValue(code)
  let release
  const pending = new Promise(resolve => { release = resolve })
  await page.route("**/api/v1/auth/recovery/verify", async route => {
    expect(route.request().postDataJSON()).toEqual({challenge_id: id, code})
    await pending
    await route.fulfill({json: {verified: true, reset_token: grant}})
  })
  await input(page).press("Enter")
  await expect(page.getByText("Checking your code.")).toBeVisible()
  await expect(page.locator(".optical-otp-capsule")).toHaveCount(0)
  release()
  await expect(page.getByRole("heading", {name: "Recovery code verified"})).toBeVisible()
  await expect(page.locator(".optical-otp-capsule")).toBeVisible()
  await expect(page.getByLabel("New password", {exact: true})).toBeFocused()
  expect(page.url()).not.toContain(grant)
  expect(await page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)]))).not.toContain(grant)
  await expect(page.getByRole("heading", {name: "Password reset complete"})).toHaveCount(0)
  await page.getByLabel("New password", {exact: true}).fill(password)
  await page.getByLabel("Confirm new password").fill("Different fixture passphrase")
  await page.getByRole("button", {name: "Reset password"}).click()
  await expect(page.getByText("The passwords must match.")).toBeVisible()
  await page.route("**/api/v1/auth/recovery/reset", route => {
    expect(route.request().postDataJSON()).toEqual({
      challenge_id: id, reset_token: grant, new_password: password, confirm_password: password,
    })
    return route.fulfill({json: {reset: true, notification_requested: true}})
  })
  await page.getByLabel("Confirm new password").fill(password)
  await page.getByRole("button", {name: "Reset password"}).click()
  await expect(page.getByRole("heading", {name: "Password reset complete"})).toBeVisible()
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/recovery-complete.png"})
  await page.getByRole("link", {name: "Continue to sign in"}).click()
  await expect(page.getByRole("heading", {name: "Sign in to ImpactTrace"})).toBeVisible()
})

test("mobile light recovery handles expiry, resend and invalid code", async ({page}) => {
  await page.setViewportSize({width: 360, height: 740})
  await page.emulateMedia({colorScheme: "light", reducedMotion: "reduce"})
  await start(page, {...challenge(0), expires_at: 1})
  await expect(page.getByText(/This code has expired/)).toBeVisible()
  await expect(input(page)).toHaveAttribute("inputmode", "numeric")
  await expect(input(page)).toHaveAttribute("autocomplete", "one-time-code")
  await page.route("**/api/v1/auth/recovery/resend", route => route.fulfill({status: 202, json: challenge()}))
  await page.getByRole("button", {name: "Resend code"}).click()
  await expect(page.getByRole("button", {name: /Resend in/})).toBeDisabled()
  await page.route("**/api/v1/auth/recovery/verify", route =>
    route.fulfill({status: 422, json: {detail: "That verification code is incorrect."}}))
  await input(page).fill(code)
  await page.getByRole("button", {name: "Verify code"}).click()
  await expect(input(page)).toHaveAttribute("aria-invalid", "true")
  await expect(page.getByText("That verification code is incorrect.")).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  if (process.env.IMPACTTRACE_CAPTURE) await page.locator(".auth-panel").screenshot({path: "test-results/recovery-light.png"})
})
