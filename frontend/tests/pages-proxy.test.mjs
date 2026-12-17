import assert from "node:assert/strict"
import test from "node:test"
import { onRequest } from "../functions/api/[[path]].js"

const env = {
  API_UPSTREAM: "https://backend.onrender.com",
  API_PUBLIC_ORIGIN: "https://portfolio.pages.dev",
  PAGES_PROXY_SECRET: "p".repeat(43),
}

test("Pages rejects insecure or absent upstream configuration", async () => {
  const request = new Request("https://portfolio.pages.dev/api/v1/auth/refresh", { method: "POST" })
  const missing = await onRequest({ request, env: {} })
  assert.equal(missing.status, 503)
  const insecure = await onRequest({ request, env: { ...env, API_UPSTREAM: "http://backend.onrender.com" } })
  assert.equal(insecure.status, 503)
  assert.equal(insecure.headers.get("cache-control"), "no-store")
  assert.match(insecure.headers.get("content-security-policy"), /frame-ancestors 'none'/)
})

test("Pages forwards the route and only the ImpactTrace session cookie", async (context) => {
  context.mock.method(globalThis, "fetch", async (url, init) => {
    assert.equal(url.href, "https://backend.onrender.com/api/v1/auth/refresh?trace=demo")
    assert.equal(init.method, "POST")
    assert.deepEqual(await new Response(init.body).json(), { sample: true })
    assert.equal(init.redirect, "manual")
    assert.equal(init.cache, "no-store")
    assert.equal(init.headers.get("authorization"), "Bearer demo")
    assert.equal(init.headers.get("cookie"), "impacttrace_refresh=demo")
    assert.equal(init.headers.get("x-forwarded-for"), null)
    assert.equal(init.headers.get("x-impacttrace-client"), "192.0.2.10")
    assert.equal(init.headers.get("x-impacttrace-proxy"), env.PAGES_PROXY_SECRET)
    const headers = new Headers({ "Cache-Control": "public, max-age=600" })
    headers.append("Set-Cookie", "impacttrace_refresh=renewed; Path=/api/v1/auth; HttpOnly; Secure; SameSite=Lax")
    headers.append("Set-Cookie", "other=ignored; Path=/")
    return Response.json({ refreshed: true }, { headers })
  })
  const request = new Request("https://portfolio.pages.dev/api/v1/auth/refresh?trace=demo", {
    method: "POST", body: '{"sample":true}',
    headers: { authorization: "Bearer demo", cookie: "other=test; impacttrace_refresh=demo",
      "x-forwarded-for": "192.0.2.50", "cf-connecting-ip": "192.0.2.10",
      "x-impacttrace-client": "192.0.2.50", "x-impacttrace-proxy": "browser input",
    },
  })
  const response = await onRequest({ request, env })
  assert.deepEqual(await response.json(), { refreshed: true })
  assert.equal(response.headers.get("cache-control"), "no-store")
  assert.deepEqual(response.headers.getSetCookie(), ["impacttrace_refresh=renewed; Path=/api/v1/auth; HttpOnly; Secure; SameSite=Lax"])
})

test("Pages proxies both protected APIs on the configured branch preview", async context => {
  const upstream = context.mock.method(globalThis, "fetch", async () =>
    Response.json({ detail: "Sign in to access this workspace." }, { status: 401 }))
  const previewEnv = { ...env, API_PUBLIC_ORIGIN: "https://staging-gemini.portfolio.pages.dev" }
  const paths = ["/api/v1/repositories", "/api/v1/ai-access"]

  for (const path of paths) {
    const request = new Request(previewEnv.API_PUBLIC_ORIGIN + path, { headers: { "cf-connecting-ip": "::1" } })
    assert.equal((await onRequest({ request, env: previewEnv })).status, 401)
  }
  assert.deepEqual(upstream.mock.calls.map(call => call.arguments[0].pathname), paths)
})

test("Pages rejects other origins when a branch preview is configured", async context => {
  const upstream = context.mock.method(globalThis, "fetch", () => assert.fail("Upstream should not be called"))
  const previewEnv = { ...env, API_PUBLIC_ORIGIN: "https://staging-gemini.portfolio.pages.dev" }
  for (const origin of [env.API_PUBLIC_ORIGIN, "https://other.portfolio.pages.dev",
    "https://staging-gemini.other.pages.dev", "https://staging-gemini.portfolio.pages.dev:8443"]) {
    const request = new Request(origin + "/api/v1/repositories", { headers: { "cf-connecting-ip": "::1" } })
    assert.equal((await onRequest({ request, env: previewEnv })).status, 503)
  }
  assert.equal(upstream.mock.callCount(), 0)
})

test("Pages production origin rejects previews and requires platform attribution", async (context) => {
  const upstream = context.mock.method(globalThis, "fetch", () => assert.fail("Upstream should not be called"))
  const preview = new Request("https://abc.portfolio.pages.dev/api/v1/repositories", { headers: { "cf-connecting-ip": "::1" } })
  const unattributed = new Request("https://portfolio.pages.dev/api/v1/repositories", {
    headers: { "x-forwarded-for": "192.0.2.8", "x-impacttrace-client": "192.0.2.10" },
  })
  assert.equal((await onRequest({ request: preview, env })).status, 503)
  assert.equal((await onRequest({ request: unattributed, env })).status, 503)
  assert.equal(upstream.mock.callCount(), 0)
})

test("Pages preserves application errors, bounds unavailable responses, and cancels on disconnect", async (context) => {
  const upstream = context.mock.method(globalThis, "fetch")
  const controller = new AbortController()
  const request = new Request("https://portfolio.pages.dev/api/v1/repositories", {
    signal: controller.signal, headers: { "cf-connecting-ip": "192.0.2.10" },
  })
  upstream.mock.mockImplementationOnce(async () => Response.json({ detail: "Rate limited" }, {
    status: 429, headers: { "Retry-After": "60" },
  }))
  const limited = await onRequest({ request, env })
  assert.equal(limited.status, 429)
  assert.equal(limited.headers.get("retry-after"), "60")
  upstream.mock.mockImplementationOnce(async () => new Response("Host unavailable", { status: 503 }))
  const unavailable = await onRequest({ request, env })
  assert.equal(unavailable.status, 503)
  assert.equal(unavailable.headers.get("content-type"), "application/json")
  upstream.mock.mockImplementationOnce(async () => Response.redirect("https://unapproved.example"))
  assert.equal((await onRequest({ request, env })).status, 503)
  upstream.mock.mockImplementationOnce(async (_url, init) => {
    controller.abort()
    assert.equal(init.signal.aborted, true)
    throw init.signal.reason
  })
  assert.equal((await onRequest({ request, env })).status, 503)
})

test("Pages forwards only Cloudflare country metadata to the authenticated origin", async context => {
  const countries = []
  context.mock.method(globalThis, "fetch", async (_url, init) => {
    countries.push(init.headers.get("x-impacttrace-country"))
    assert.equal(init.headers.get("cf-ipcountry"), null)
    assert.equal(init.headers.get("x-impacttrace-proxy"), env.PAGES_PROXY_SECRET)
    return Response.json({ ok: true })
  })
  for (const country of [undefined, "DE", "US", "US,GB"]) {
    const request = new Request("https://portfolio.pages.dev/api/v1/ai-access", {
      headers: { "cf-connecting-ip": "192.0.2.1", "cf-ipcountry": "CA", "x-impacttrace-country": "CA" },
    })
    if (country !== undefined) Object.defineProperty(request, "cf", { value: { country } })
    assert.equal((await onRequest({ request, env })).status, 200)
  }
  assert.deepEqual(countries, [null, "DE", "US", null])
})
