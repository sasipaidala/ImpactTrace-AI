const protection = {
  "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY", "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()", "Strict-Transport-Security": "max-age=31536000",
}

function error(detail, status = 503) {
  return Response.json({ detail }, { status, headers: protection })
}

function exactOrigin(value, suffix) {
  const url = new URL(value)
  if (url.protocol !== "https:" || (value !== url.origin && value !== url.origin + "/")
      || !new RegExp(`^[a-z0-9-]+\\.${suffix}$`).test(url.hostname) || url.port) throw new Error("Invalid origin")
  return url
}

export async function onRequest({ request, env }) {
  let upstream
  let frontend
  try {
    upstream = exactOrigin(env.API_UPSTREAM, "onrender\\.com")
    frontend = exactOrigin(env.API_PUBLIC_ORIGIN, "(?:[a-z0-9-]+\\.)?pages\\.dev")
  } catch {
    return error("The API is unavailable on this deployment.")
  }
  if (!/^[A-Za-z0-9_-]{43,128}$/.test(env.PAGES_PROXY_SECRET || "")) {
    return error("The API is unavailable on this deployment.")
  }

  const incoming = new URL(request.url)
  if (incoming.origin !== frontend.origin) return error("The API is unavailable on this deployment.")
  if (!incoming.pathname.startsWith("/api/v1/")) return error("API route not found.", 404)
  const address = request.headers.get("CF-Connecting-IP")
  if (!address || !/^[0-9a-f:.]{2,45}$/i.test(address)) return error("Client attribution is unavailable.")
  upstream.pathname = incoming.pathname
  upstream.search = incoming.search
  const headers = new Headers()
  for (const name of ["accept", "authorization", "content-type", "content-length", "origin",
    "access-control-request-headers", "access-control-request-method"]) {
    const value = request.headers.get(name)
    if (value !== null) headers.set(name, value)
  }
  headers.set("x-impacttrace-proxy", env.PAGES_PROXY_SECRET)
  headers.set("x-impacttrace-client", address)
  const country = request.cf?.country
  if (typeof country === "string" && /^[A-Z]{2}$/.test(country)) {
    headers.set("x-impacttrace-country", country)
  }
  const session = incoming.pathname.startsWith("/api/v1/auth/") && request.headers.get("cookie")
    ?.split(";").map(value => value.trim()).find(value => value.startsWith("impacttrace_refresh="))
  if (session) headers.set("cookie", session)
  try {
    const response = await fetch(upstream, {
      method: request.method, headers, body: request.body, redirect: "manual",
      cache: "no-store", signal: AbortSignal.any([request.signal, AbortSignal.timeout(80000)]),
    })
    if ((response.status >= 300 && response.status < 400) ||
        ([502, 503, 504].includes(response.status) && !response.headers.get("content-type")?.includes("application/json"))) {
      await response.body?.cancel()
      return error("The backend is starting or temporarily unavailable. Try again shortly.")
    }
    const outgoing = new Headers(protection)
    for (const name of ["content-type", "content-disposition", "retry-after", "vary",
      "access-control-allow-origin", "access-control-allow-credentials",
      "access-control-allow-headers", "access-control-allow-methods", "access-control-max-age"]) {
      const value = response.headers.get(name)
      if (value !== null) outgoing.set(name, value)
    }
    if (incoming.pathname.startsWith("/api/v1/auth/")) {
      for (const cookie of response.headers.getSetCookie()) {
        if (cookie.startsWith("impacttrace_refresh=") && !/;\s*domain=/i.test(cookie)) {
          outgoing.append("set-cookie", cookie)
        }
      }
    }
    return new Response(response.body, { status: response.status, headers: outgoing })
  } catch {
    return error("Could not reach the backend. Try again shortly.")
  }
}
