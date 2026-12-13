import { startTransition, useCallback, useEffect, useRef, useState } from "react"
import { readApi } from "./api"

export function useRemote<T>(path: string | null) {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string }>({ path: null, data: null, error: "" })
  const [attempt, setAttempt] = useState<{ path: string | null; count: number }>()
  const handled = useRef(attempt)
  const refresh = useCallback(() => setAttempt(previous => ({ path, count: (previous?.count ?? 0) + 1 })), [path])
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    const force = attempt !== handled.current && attempt?.path === path
    handled.current = attempt
    readApi<T>(path, controller.signal, force).then(
      data => { if (!controller.signal.aborted) setState({ path, data, error: "" }) },
      error => { if (!controller.signal.aborted) setState({ path, data: null, error: describe(error) }) },
    )
    return () => controller.abort()
  }, [path, attempt])
  const current = state.path === path
  return { data: current ? state.data : null, error: current ? state.error : "", loading: Boolean(path && !current), refresh }
}

export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const running = useRef(false)
  async function run(work: () => Promise<void>) {
    if (running.current) return
    running.current = true
    setBusy(true)
    setError("")
    try { await work() } catch (reason) { setError(describe(reason)) } finally { running.current = false; setBusy(false) }
  }
  return { busy, error, run, clearError: () => setError("") }
}

export function describe(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Try again."
}

export function go(path: string) {
  if (window.location.pathname + window.location.search !== path) history.pushState(null, "", path)
  window.dispatchEvent(new PopStateEvent("popstate"))
}

export function useLocation() {
  const [location, setLocation] = useState(window.location.pathname + window.location.search)
  const previous = useRef(location)
  useEffect(() => {
    const sync = () => {
      const next = window.location.pathname + window.location.search
      const insideWorkspace = previous.current.startsWith("/app") && next.startsWith("/app")
      previous.current = next
      if (insideWorkspace) startTransition(() => setLocation(next))
      else setLocation(next)
    }
    window.addEventListener("popstate", sync)
    return () => window.removeEventListener("popstate", sync)
  }, [])
  return location
}
