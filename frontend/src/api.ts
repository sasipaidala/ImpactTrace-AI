import type { Session } from "./types"

const base = (import.meta.env?.VITE_API_BASE_URL || "").replace(/\/$/, "")
let accessToken = ""
let accessOwner = ""
let sessionGeneration = 0
let restoring: Promise<Session | null> | null = null
const sessionMutation = /^\/auth\/(login|register|demo|password|logout)$/
const changes = typeof window !== "undefined" && typeof BroadcastChannel === "function"
  ? new BroadcastChannel("impacttrace-workspace") : null

type Read = { value: Promise<unknown>; controller: AbortController; expires: number }
const reads = new Map<string, Read>()
const readLimit = 24

export class ApiError extends Error {
  readonly status: number

  readonly retryAfter?: number

  constructor(message: string, status: number, retryAfter?: number) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.retryAfter = retryAfter
  }
}

function clearReads(matches: (path: string) => boolean = () => true) {
  for (const [path, entry] of reads) {
    if (matches(path)) {
      entry.controller.abort()
      reads.delete(path)
    }
  }
}

export function setToken(value: string, owner = "") {
  if (value !== accessToken || owner !== accessOwner) {
    sessionGeneration++
    restoring = null
    clearReads()
  }
  accessToken = value
  accessOwner = owner
}

export function onWorkspaceChange(sessionEnded: () => void, repositoryDeleted: () => void) {
  const receive = ({ data }: MessageEvent) => {
    if (data === "session-changed") sessionEnded()
    if (data === "repository-deleted") {
      sessionGeneration++
      restoring = null
      clearReads()
      repositoryDeleted()
    }
  }
  changes?.addEventListener("message", receive)
  return () => changes?.removeEventListener("message", receive)
}

async function withSessionLock<T>(run: () => Promise<T>): Promise<T> {
  return await (globalThis.navigator?.locks?.request("impacttrace-session", run) ?? run())
}

function requireGeneration(generation: number) {
  if (generation !== sessionGeneration) throw new ApiError("The workspace session changed.", 401)
}

function sessionId(token: string): string | undefined {
  try {
    const payload = token.split(".")[1].replaceAll("-", "+").replaceAll("_", "/")
    const id: unknown = JSON.parse(atob(payload)).sid
    return typeof id === "string" ? id : undefined
  } catch {
    return undefined
  }
}

export type TransferProgress = (percent: number | null) => void
type RequestOptions = RequestInit & { onUpload?: TransferProgress }

// Only multipart uploads need XHR. Keep authorization, renewal, timeout and
// generation checks on the same path as every other API write.
function postForm(url: string, body: FormData, headers: Headers, signal: AbortSignal, progress: TransferProgress) {
  return new Promise<Response>((resolve, reject) => {
    signal.throwIfAborted()
    const request = new XMLHttpRequest()
    request.open("POST", url)
    request.withCredentials = true
    headers.forEach((value, key) => request.setRequestHeader(key, value))
    const abort = () => request.abort()
    request.onloadend = () => signal.removeEventListener("abort", abort)
    request.onerror = request.onabort = () => reject(new Error("Upload interrupted."))
    request.upload.onprogress = e => progress(e.lengthComputable && e.total ? Math.floor(100 * e.loaded / e.total) : null)
    request.upload.onload = () => progress(100)
    request.onload = () => {
      const status = request.status
      if (status < 200 || status > 599) return reject(new Error("No upload response."))
      resolve(new Response([204,205,304].includes(status) ? null : request.responseText, {
        status, headers: { "Content-Type": request.getResponseHeader("Content-Type") || "" },
      }))
    }
    progress(null)
    signal.addEventListener("abort", abort, { once: true })
    request.send(body)
  })
}

async function fetchApi(path: string, init: RequestOptions = {}) {
  const headers = new Headers(init.headers)
  if (accessToken) headers.set("Authorization", "Bearer " + accessToken)
  if (typeof init.body === "string") headers.set("Content-Type", "application/json")
  const timeout = AbortSignal.timeout(85000)
  try {
    const signal = init.signal ? AbortSignal.any([timeout, init.signal]) : timeout
    const url = base + "/api/v1" + path
    if (init.onUpload && init.method === "POST" && init.body instanceof FormData) {
      return await postForm(url, init.body, headers, signal, init.onUpload)
    }
    return await fetch(url, { ...init, headers, credentials: "include", signal })
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError("The backend could not be reached. If hosted on Render, give it a minute to start and retry.", 503)
  }
}

export async function restore() {
  if (!restoring) {
    const generation = sessionGeneration
    const request = withSessionLock(async () => {
      if (generation !== sessionGeneration) return null
      const response = await fetchApi("/auth/refresh", { method: "POST" })
      if (generation !== sessionGeneration) return null
      if (response.status === 401) return null
      if (!response.ok) throw await responseError(response)
      const session = await readJson<Session>(response)
      if (generation !== sessionGeneration) return null
      if (accessOwner) {
        // A different cookie can arrive from another tab. Keep the mounted workspace tied to its own session.
        const current = sessionId(accessToken)
        if (!current || current !== sessionId(session.access_token) || accessOwner !== session.user.id) return null
        accessToken = session.access_token
      } else setToken(session.access_token, session.user.id)
      return session
    }).finally(() => { if (restoring === request) restoring = null })
    restoring = request
  }
  return restoring
}

async function responseError(response: Response) {
  const result = await response.json().catch(() => null)
  const retry = Number(result?.retry_after ?? response.headers.get("Retry-After"))
  return new ApiError(typeof result?.detail === "string" ? result.detail : "The request failed. Try again shortly.", response.status,
    Number.isFinite(retry) && retry > 0 ? retry : undefined)
}

async function checked(path: string, init?: RequestOptions) {
  const generation = sessionGeneration
  let response = await fetchApi(path, init)
  if (response.status === 401 && !path.startsWith("/auth/")) {
    init?.signal?.throwIfAborted()
    const owner = accessOwner
    if (generation !== sessionGeneration) throw new ApiError("The workspace session changed.", 401)
    const renewed = await restore()
    init?.signal?.throwIfAborted()
    if (renewed?.user.id === owner && generation === sessionGeneration) response = await fetchApi(path, init)
    else if (generation === sessionGeneration) window.dispatchEvent(new Event("session-expired"))
  }
  if (!response.ok) throw await responseError(response)
  return response
}

function readJson<T>(response: Response): Promise<T> {
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new ApiError("The API is starting or the connection is misconfigured. Try again soon.", 503)
  }
  return response.json()
}

export async function api<T>(path: string, init?: RequestOptions): Promise<T> {
  const generation = sessionGeneration
  const send = async () => {
    requireGeneration(generation)
    const result = await readJson<T>(await checked(path, init))
    requireGeneration(generation)
    if (init?.method && init.method !== "GET") {
      if (/^\/repositories\//.test(path)) clearReads()
      if (/^\/pull-requests\//.test(path)) clearReads(key => key.startsWith("/architecture/"))
      if (init.method === "DELETE" && /^\/repositories\//.test(path)) changes?.postMessage("repository-deleted")
    }
    return result
  }
  if (!sessionMutation.test(path)) return send()
  return withSessionLock(async () => {
    const result = await send()
    if (path !== "/auth/register" || !(result && typeof result === "object" && "verification_required" in result)) {
      changes?.postMessage("session-changed")
    }
    return result
  })
}

export function readApi<T>(path: string, signal: AbortSignal, force: boolean): Promise<T> {
  // Snapshot IDs are server-generated and unique. The full path also keys source files and repository branch lists.
  const scoped = /^\/(?:architecture|sources)\/[^/?]+(?:\?.*)?$|^\/repositories\/[^/?]+\/branches$/.test(path)
  if (!accessOwner || !scoped) return api<T>(path, { signal })
  const now = Date.now()
  const prior = reads.get(path)
  if (prior && (!force || prior.expires === Infinity) && prior.expires > now) {
    reads.delete(path)
    reads.set(path, prior)
    return prior.value as Promise<T>
  }
  for (const [key, entry] of reads) if (entry.expires <= now) reads.delete(key)
  if (reads.size >= readLimit) {
    const oldest = [...reads].find(([, entry]) => entry.expires !== Infinity)
    if (!oldest) return api<T>(path, { signal })
    reads.delete(oldest[0])
  }
  const controller = new AbortController()
  const entry: Read = {
    controller,
    expires: Infinity,
    value: api<T>(path, { signal: controller.signal }).then(value => {
      entry.expires = Date.now() + 30_000
      return value
    }, error => {
      if (reads.get(path) === entry) reads.delete(path)
      throw error
    }),
  }
  reads.set(path, entry)
  return entry.value as Promise<T>
}

export function payload(data: unknown, method = "POST"): RequestInit {
  return { method, body: JSON.stringify(data) }
}

export function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 3000)
}

export async function download(path: string, filename: string, progress?: TransferProgress) {
  const generation = sessionGeneration
  const response = await checked(path)
  const type = response.headers.get("content-type")?.split(";")[0]
  if (type !== (filename.endsWith(".pdf") ? "application/pdf" : "text/csv")) {
    throw new ApiError("The export returned an unexpected file type. Please retry.", 502)
  }
  const total = Number(response.headers.get("content-length"))
  let blob: Blob
  if (progress && response.body && total > 0 && !response.headers.has("content-encoding")) {
    const reader = response.body.getReader()
    const parts: BlobPart[] = []
    let bytes = 0
    try {
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        requireGeneration(generation)
        parts.push(value)
        bytes += value.byteLength
        progress(Math.floor(bytes * 100 / total))
      }
    } finally { reader.releaseLock() }
    if (bytes !== total) throw new Error("Incomplete export. Please retry.")
    blob = new Blob(parts, { type })
  } else blob = await response.blob()
  requireGeneration(generation)
  save(blob, filename)
}
