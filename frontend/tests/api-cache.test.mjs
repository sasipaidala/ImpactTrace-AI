import { test } from "node:test"
import assert from "node:assert/strict"
import { api, payload, readApi, setToken } from "../src/api.ts"

test("owned reads share requests only within the same session and exact repository or snapshot path", async context => {
  const calls = []
  context.mock.method(globalThis, "fetch", async (url, request) => {
    calls.push({ url, token: request.headers.get("authorization") })
    return Response.json({ request: calls.length })
  })
  context.after(() => setToken(""))
  const read = (path, force = false) => readApi(path, new AbortController().signal, force)
  const source = "/sources/revision-a?path=example.py"
  const branches = "/repositories/repository-a/branches"

  setToken("test-session-one", "user-a")
  assert.deepEqual(await Promise.all([read(source), read(source)]), [{ request: 1 }, { request: 1 }])
  await read("/sources/revision-b?path=example.py")
  await read(branches)
  await read(branches)
  await read("/repositories/repository-b/branches")
  assert.equal(calls.length, 4)
  await read(source, true)
  assert.equal(calls.length, 5)
  await api("/repositories/repository-a", { method: "DELETE" })
  await read(source)
  assert.equal(calls.length, 7)

  setToken("test-session-two", "user-b")
  await read(source)
  assert.equal(calls.length, 8)
  assert.equal(calls.at(-1).token, "Bearer test-session-two")
})

test("failed reads can retry and an account change aborts pending owned reads", async context => {
  const path = "/architecture/snapshot"
  let calls = 0
  context.mock.method(globalThis, "fetch", (_url, { signal }) => {
    calls++
    if (calls === 1) return Promise.resolve(Response.json({ detail: "Try again" }, { status: 503 }))
    if (calls === 3) return Promise.resolve(Response.json({ snapshot: "replacement" }))
    return new Promise((_, reject) => signal.addEventListener("abort", () => reject(signal.reason), { once: true }))
  })
  context.after(() => setToken(""))
  const read = () => readApi(path, new AbortController().signal, false)
  setToken("test-session-one", "user-a")
  await assert.rejects(read(), { status: 503 })
  const old = read()
  const cancelled = assert.rejects(old, { name: "AbortError" })
  setToken("test-session-two", "user-b")
  assert.deepEqual(await read(), { snapshot: "replacement" })
  await cancelled
  assert.equal(calls, 3)
})

test("ordinary private responses are discarded after a session switch", async context => {
  let reply
  context.mock.method(globalThis, "fetch", () => new Promise(resolve => { reply = resolve }))
  context.after(() => setToken(""))
  setToken("test-session-one", "user-a")
  const previous = api("/history/snapshot")
  setToken("test-session-two", "user-b")
  reply(Response.json({ private: "synthetic history" }))
  await assert.rejects(previous, { status: 401 })
})

test("email registration keeps pending state and exposes server retry delays", async context => {
  context.mock.method(globalThis, "fetch", async (url, request) => {
    assert.equal(request.method, "POST")
    if (url.endsWith("/register")) {
      return Response.json({ verification_required: true, challenge_id: "pending" }, { status: 202 })
    }
    if (url.endsWith("/resend")) {
      return Response.json({ detail: "Wait before resending", retry_after: 42 }, { status: 429 })
    }
    return Response.json({ detail: "Service busy" }, { status: 503, headers: { "Retry-After": "5" } })
  })
  const result = await api("/auth/register", payload({ email: "fixture@example.test" }))
  assert.deepEqual(result, { verification_required: true, challenge_id: "pending" })
  await assert.rejects(api("/auth/register/resend", payload({ challenge_id: "pending" })), { status: 429, retryAfter: 42 })
  await assert.rejects(api("/auth/register/verify", payload({ challenge_id: "pending" })), { status: 503, retryAfter: 5 })
})
