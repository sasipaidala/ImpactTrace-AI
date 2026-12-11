import { lazy, Suspense, useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { api, onWorkspaceChange, payload, restore, setToken } from "./api"
import { describe, go, useAction, useLocation } from "./hooks"
import type { Session, Theme } from "./types"
import { Brand, ErrorBox, Loading } from "./ui"
import { WorkspaceMotion, useMediaQuery } from "./workspace-motion"
import "./style.css"

const Account = lazy(() => import("./Account").then(module => ({ default: module.Account })))
const Landing = lazy(() => import("./Landing").then(module => ({ default: module.Landing })))
const Workspace = lazy(() => import("./Workspace"))

function initialTheme(): Theme {
  const item = localStorage.getItem("impacttrace-theme")
  return item === "light" || item === "dark" ? item : "system"
}

function useTheme() {
  const [theme, setTheme] = useState<Theme>(initialTheme)
  const systemDark = useMediaQuery("(prefers-color-scheme: dark)")
  const dark = theme === "system" ? systemDark : theme === "dark"
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light"
    document.querySelector("meta[name=theme-color]")?.setAttribute("content", dark ? "#0b111b" : "#f4f7fa")
    localStorage.setItem("impacttrace-theme", theme)
  }, [theme, dark])
  return { theme, setTheme, dark }
}

function App() {
  const location = useLocation()
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const [restoreError, setRestoreError] = useState("")
  const [restoreAttempt, setRestoreAttempt] = useState(0)
  const [workspaceEpoch, setWorkspaceEpoch] = useState(0)
  const { theme, setTheme, dark } = useTheme()
  const demo = useAction()
  useEffect(() => {
    let live = true
    void restore().then(
      found => { if (live) setSession(found) },
      error => { if (live) setRestoreError(describe(error)) },
    ).finally(() => { if (live) setLoading(false) })
    const ended = () => {
      setToken("")
      setSession(null)
      setLoading(false)
      setRestoreError("")
      if (window.location.pathname.startsWith("/app")) go("/login")
    }
    const restoredPage = (event: PageTransitionEvent) => { if (event.persisted) ended() }
    const stop = onWorkspaceChange(ended, () => setWorkspaceEpoch(value => value + 1))
    window.addEventListener("session-expired", ended)
    window.addEventListener("pageshow", restoredPage)
    return () => {
      live = false
      stop()
      window.removeEventListener("session-expired", ended)
      window.removeEventListener("pageshow", restoredPage)
    }
  }, [restoreAttempt])
  const accept = (next: Session) => {
    setToken(next.access_token, next.user.id)
    setSession(next)
    setRestoreError("")
    if (next.user.preferences.theme) setTheme(next.user.preferences.theme)
  }
  const enter = () => void demo.run(async () => {
    const current = session ?? (loading ? await restore() : null)
    accept(current?.user.demo ? current : await api<Session>("/auth/demo", payload({})))
    go("/app")
  })
  const pathname = location.split("?")[0]
  if (pathname.startsWith("/app")) {
    if (loading) return <div className="auth-page"><header><Brand/></header><Loading label="Restoring workspace"/></div>
    if (!session && restoreError) return <div className="auth-page"><header><Brand/></header><main className="auth-panel panel">
      <h1>Could not restore workspace</h1>
      <ErrorBox message={restoreError} retry={() => {
        setRestoreError("")
        setLoading(true)
        setRestoreAttempt(attempt => attempt + 1)
      }}/>
    </main></div>
    if (!session) return <Account register={false} accept={accept} enter={enter} demoBusy={demo.busy} demoError={demo.error}/>
    return <Workspace key={session.user.id + ":" + workspaceEpoch} user={session.user} update={user => setSession({ ...session, user })} location={location}
      theme={theme} dark={dark} setTheme={setTheme} logout={async () => { await api("/auth/logout", payload({})); setToken(""); setSession(null); go("/") }}/>
  }
  if (pathname === "/login" || pathname === "/register") return <Account key={pathname}
    register={pathname === "/register" && import.meta.env.VITE_REGISTRATION_MODE !== "disabled"}
    accept={accept} enter={enter} demoBusy={demo.busy} demoError={demo.error}/>
  return <Landing enter={enter} busy={demo.busy} error={demo.error} signedIn={Boolean(session)}/>
}

createRoot(document.getElementById("root")!).render(<WorkspaceMotion><Suspense fallback={<Loading label="Loading ImpactTrace AI"/>}><App/></Suspense></WorkspaceMotion>)
