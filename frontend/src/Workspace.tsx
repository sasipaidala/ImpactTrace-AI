import { lazy, Suspense, useEffect, useRef, useState } from "react"
import * as m from "motion/react-m"
import {
  Activity, ArrowRight, Bell, BookOpen, Braces, ChevronDown, CircleHelp, FileCode2, FileText, GitBranch, ShieldCheck, GitPullRequest,
  History as HistoryIcon, LayoutDashboard, LogOut, Menu, Network, PanelLeftClose, Search, Settings as SettingsIcon,
  Sparkles, Terminal, X,
} from "lucide-react"
import { NavigationLens } from "./NavigationLens"
import type { GraphMemory } from "./architecture-view"
import { go, useAction, useRemote } from "./hooks"
import type { Graph, Node, Repo, Theme, User } from "./types"
import { Brand, Crumbs, Dialog, Empty, ErrorBox, Flag, Heading, IconButton, Loading, NavLink, Panel, ThemeToggle, Toast, utc } from "./ui"
import { useMediaQuery, useReveal } from "./workspace-motion"

const OverviewScreen = lazy(() => import("./Overview").then(module => ({ default: module.OverviewScreen })))
const Repositories = lazy(() => import("./Repositories").then(module => ({ default: module.Repositories })))
const Settings = lazy(() => import("./Account").then(module => ({ default: module.Settings })))
const Architecture = lazy(() => import("./Architecture").then(module => ({ default: module.Architecture })))
const WorkflowArchitect = lazy(() => import("./WorkflowArchitect"))
const Files = lazy(() => import("./Files").then(module => ({ default: module.Files })))
const Changes = lazy(() => import("./Changes").then(module => ({ default: module.Changes })))
const Simulator = lazy(() => import("./Simulator").then(module => ({ default: module.Simulator })))
const PullRequests = lazy(() => import("./PullRequests").then(module => ({ default: module.PullRequests })))
const History = lazy(() => import("./History").then(module => ({ default: module.History })))
const Incidents = lazy(() => import("./Incidents").then(module => ({ default: module.Incidents })))
const Logs = lazy(() => import("./Logs").then(module => ({ default: module.Logs })))
const RepositoryHealth = lazy(() => import("./RepositoryHealth").then(module => ({ default: module.RepositoryHealth })))
const Assistant = lazy(() => import("./Intelligence").then(module => ({ default: module.Assistant })))
const Reports = lazy(() => import("./Intelligence").then(module => ({ default: module.Reports })))
const Help = lazy(() => import("./Intelligence").then(module => ({ default: module.Help })))

const Administration = lazy(() => import("./Intelligence").then(module => ({ default: module.Administration })))

const sections = [
  { label: "WORKSPACE", items: [
    { id: "overview", name: "Overview", icon: LayoutDashboard, address: "/app" },
    { id: "repositories", name: "Repositories", icon: GitBranch },
    { id: "history", name: "Analysis history", icon: HistoryIcon },
  ] },
  { label: "UNDERSTAND", items: [
    { id: "health", name: "Repository Health", icon: ShieldCheck },
    { id: "architecture", name: "Architecture Intelligence", icon: Network },
    { id: "workflows", name: "Workflow Architect", icon: GitBranch },
    { id: "code", name: "Code explorer", icon: FileCode2 },
  ] },
  { label: "CHANGE", items: [
    { id: "impact", name: "Impact analysis", icon: Activity },
    { id: "simulator", name: "What-if simulator", icon: Braces },
    { id: "pull-requests", name: "Pull requests", icon: GitPullRequest },
  ] },
  { label: "INVESTIGATE", items: [
    { id: "incidents", name: "Incidents", icon: Terminal },
    { id: "logs", name: "Log explorer", icon: BookOpen },
    { id: "assistant", name: "AI assistant", icon: Sparkles },
  ] },
  { label: "OUTPUT", items: [
    { id: "reports", name: "Reports", icon: FileText },
  ] },
  { label: "SYSTEM", items: [
    { id: "settings", name: "Settings", icon: SettingsIcon },
    { id: "help", name: "Help and Support", icon: CircleHelp },
    { id: "admin", name: "Administration", icon: ShieldCheck },
  ] },
]
const allPages = sections.flatMap(section => section.items)
type Page = typeof allPages[number]
const href = (item: Page) => item.address || "/app/" + item.id
const graphPages = new Set(["overview", "architecture", "workflows", "code", "impact", "simulator", "incidents", "logs"])
const snapshotPages = new Set([...graphPages, "assistant", "health", "history", "pull-requests", "reports"])

function CommandPalette({ graph, close, nav }: { nav: Page[]; graph: Graph | null; close: () => void }) {
  const [search, setSearch] = useState("")
  const results = useRef<HTMLDivElement>(null)
  const filter = search.trim().toLowerCase()
  const pages = nav.filter(item => item.name.toLowerCase().includes(filter) ||
    (item.id === "architecture" && "dependency explorer dependencies".includes(filter)))
  const destination = (item: Page) => item.id === "architecture" && filter.startsWith("dep")
    ? "/app/architecture?scope=symbols&layout=grid" : href(item)
  const components = filter ? graph?.nodes.filter(node => node.id.toLowerCase().includes(filter)).slice(0, 10) ?? [] : []
  const select = (path: string) => { go(path); close() }
  function componentRoute(node: Node) {
    return "/app/architecture?" + new URLSearchParams({ node: node.id, snapshot: graph?.snapshot.id ?? "" })
  }
  return <Dialog title="Search workspace" onClose={close}>
    <label className="inline-input palette-input"><Search size={19}/><input data-dialog-focus aria-label="Search pages and symbols"
      placeholder="Search pages and symbols…" value={search} onChange={event => setSearch(event.target.value)} onKeyDown={event => {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault()
          results.current?.querySelector<HTMLButtonElement>(event.key === "ArrowDown" ? "button:first-of-type" : "button:last-of-type")?.focus()
        } else if (event.key === "Enter") {
          event.preventDefault()
          if (pages[0]) select(destination(pages[0]))
          else if (components[0]) select(componentRoute(components[0]))
        }
      }}/><kbd>Esc</kbd></label>
    <div className="palette-results" ref={results} onKeyDown={event => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return
      const items = Array.from(event.currentTarget.querySelectorAll("button"))
      const index = items.indexOf(document.activeElement as HTMLButtonElement)
      if (index < 0) return
      event.preventDefault()
      items[(index + items.length + (event.key === "ArrowDown" ? 1 : -1)) % items.length]?.focus()
    }}>{pages.map(item => <button key={item.id} onClick={() => select(destination(item))}><item.icon size={17}/>{item.name}<ArrowRight size={15}/></button>)}
      {components.map(node => <button key={node.id} onClick={() => select(componentRoute(node))}><Braces size={17}/>{node.id}<ArrowRight size={15}/></button>)}
      {!pages.length && !components.length && <p className="muted">No pages or symbols match.</p>}</div>
  </Dialog>
}

export default function Workspace({ user, update, location, theme, dark, setTheme, logout }: {
  user: User; update: (user: User) => void; location: string; theme: Theme; dark: boolean; setTheme: (theme: Theme) => void; logout: () => Promise<void>;
}) {
  const repoData = useRemote<Repo[]>("/repositories")
  const repos = repoData.data ?? []
  const [selection, setSelection] = useState<{ repo: string; snapshot?: string }>({ repo: "" })
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(false)
  const [command, setCommand] = useState(false)
  const [notifications, showNotifications] = useState(false)
  const [profile, showProfile] = useState(false)
  const [toast, setToast] = useState("")
  const drawer = useMediaQuery("(max-width: 910px)")
  const mobileTrigger = useRef<HTMLButtonElement>(null)
  const mobileClose = useRef<HTMLButtonElement>(null)
  const profileTrigger = useRef<HTMLButtonElement>(null)
  const reveal = useReveal()
  const exit = useAction()
  const url = new URL(location, window.location.origin)
  const page = url.pathname.split("/")[2] || "overview"
  const [graphMemory] = useState<GraphMemory>(() => new Map())
  const nav = allPages.filter(item => item.id !== "admin" || user.role === "administrator")
  const section = nav.find(item => item.id === page)
  const pinned = snapshotPages.has(page) ? url.searchParams.get("snapshot") : null
  const pinnedRepo = pinned ? repos.find(item => item.snapshots.some(snap => snap.id === pinned)) : undefined
  const repo = pinnedRepo ?? repos.find(item => item.id === selection.repo) ?? repos[0]
  const snapshot = pinned ? pinnedRepo?.snapshots.find(item => item.id === pinned) :
    repo?.snapshots.find(item => item.id === selection.snapshot) ?? repo?.snapshots[0]
  useEffect(() => {
    if (pinned && snapshot?.id === pinned && repo) setSelection({ repo: repo.id, snapshot: pinned })
  }, [pinned, repo?.id, snapshot?.id])
  const needsGraph = graphPages.has(page)
  const wrongRevision = Boolean(pinned && !snapshot)
  const graphData = useRemote<Graph>(snapshot && !wrongRevision && (command || needsGraph) ? "/architecture/" + snapshot.id : null)
  const graph = graphData.data
  const busy = repos.some(item => ["queued", "running"].includes(item.job?.status || ""))

  useEffect(() => {
    if (!busy) return
    const timer = window.setInterval(repoData.refresh, 1800)
    return () => clearInterval(timer)
  }, [busy, repoData.refresh])
  useEffect(() => {
    const press = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault()
        setCommand(previous => !previous)
      }
    }
    window.addEventListener("keydown", press)
    return () => window.removeEventListener("keydown", press)
  }, [])
  useEffect(() => { if (toast) { const timeout = setTimeout(() => setToast(""), 3600); return () => clearTimeout(timeout) } }, [toast])
  useEffect(() => { window.scrollTo({ top: 0 }); showProfile(false) }, [location])
  // Close at navigation start. A slow page import must not close a newly reopened drawer.
  useEffect(() => {
    const dismiss = () => setMobile(false)
    window.addEventListener("popstate", dismiss)
    return () => window.removeEventListener("popstate", dismiss)
  }, [])
  useEffect(() => { document.title = (section?.name ?? "Workspace") + " | ImpactTrace AI" }, [section?.name])
  useEffect(() => {
    if (drawer && mobile) mobileClose.current?.focus({ preventScroll: true })
  }, [drawer, mobile])
  useEffect(() => {
    if (!profile) return
    const close = (event: PointerEvent) => {
      if (!(event.target instanceof Node) || !profileTrigger.current?.parentElement?.contains(event.target)) showProfile(false)
    }
    document.addEventListener("pointerdown", close)
    return () => document.removeEventListener("pointerdown", close)
  }, [profile])

  function closeMobile() {
    setMobile(false)
    mobileTrigger.current?.focus({ preventScroll: true })
  }

  function choose(repoId: string, snapshotId?: string) {
    setSelection({ repo: repoId, snapshot: snapshotId })
    if (url.searchParams.has("snapshot") || url.searchParams.has("id") || url.searchParams.has("analysis") || url.searchParams.has("incident")) go(url.pathname)
  }
  function signOut() { void exit.run(logout) }

  let content
  if (!section) content = <Panel><Empty title="Page unavailable" action={<NavLink className="button" to="/app">Return to overview</NavLink>}/></Panel>
  else if (pinned && repoData.loading) content = <Loading label="Loading repository snapshot"/>
  else if (wrongRevision && !repoData.error) content = <Panel><Empty title="Snapshot unavailable"
    action={<NavLink className="button" to="/app/repositories">Choose a repository</NavLink>}>
    Choose an accessible revision to continue.
  </Empty></Panel>
  else if (wrongRevision) content = null
  else if (page === "overview") content = <OverviewScreen repo={repo} snapshot={snapshot} graph={graph} demo={user.demo}
    graphLoading={graphData.loading} graphError={graphData.error} retryGraph={graphData.refresh} scopeLoading={repoData.loading}/>
  else if (page === "repositories") content = <Repositories repos={repos} demo={user.demo} onChange={repoData.refresh} select={item => choose(item.id)} notify={setToast}/>
  else if (page === "settings") content = <Settings user={user} setUser={update} theme={theme} setTheme={setTheme} notify={setToast} logout={signOut}/>
  else if (page === "admin" && user.role === "administrator") content = <Administration/>
  else if (page === "help") content = <Help/>
  else if (repoData.loading || (needsGraph && graphData.loading)) content = <Loading label="Loading repository snapshot"/>
  else if (needsGraph && graphData.error) content = <ErrorBox message={graphData.error} retry={graphData.refresh}/>
  else if (!repo || !snapshot) content = <><Heading title={section.name}/><Panel><Empty title={busy ? "Analysis in progress" : "No snapshot selected"}
    action={<NavLink to="/app/repositories" className="button primary">Open repositories <ArrowRight size={16}/></NavLink>}>
    {busy ? "The repository workspace will update when its scan finishes." : "Connect a supported repository or select an existing snapshot."}
  </Empty></Panel></>
  else {
    const query = url.searchParams
    const key = snapshot.id + location
    if (page === "pull-requests") content = <PullRequests key={key} repo={repo} snapshot={snapshot}/>
    else if (page === "assistant") content = <Assistant key={key} snapshot={snapshot} repo={repo} query={query}/>
    else if (page === "health") content = <RepositoryHealth key={key} snapshot={snapshot} repo={repo} refreshRepositories={repoData.refresh}/>
    else if (page === "reports") content = <Reports key={key} snapshot={snapshot} query={query} notify={setToast}/>
    else if (page === "history") content = <History key={key} snapshot={snapshot} choose={id => choose(repo.id, id)}/>
    else if (graph) switch (page) {
      case "architecture": content = <Architecture key={key} graph={graph} memory={graphMemory} query={query}/>; break
      case "workflows": content = <WorkflowArchitect key={key} graph={graph}/>; break
      case "code": content = <Files key={key} graph={graph} query={query} notify={setToast} demo={user.demo}/>; break
      case "impact": content = <Changes key={key} snapshot={snapshot} graph={graph} query={query}/>; break
      case "simulator": content = <Simulator key={key} snapshot={snapshot} graph={graph} query={query} demo={user.demo} notify={setToast}/>; break
      case "incidents": content = <Incidents key={key} snapshot={snapshot} graph={graph} query={query} notify={setToast}/>; break
      case "logs": content = <Logs key={key} snapshot={snapshot} graph={graph} demo={user.demo} notify={setToast}/>; break
    }
  }

  return <div className={"app-shell " + (collapsed ? "app-collapsed " : "") + (drawer && mobile ? "mobile-open" : "")}>
    <a className="skip-link" href="#page-main">Skip to content</a>
    <aside id="workspace-sidebar" className="sidebar" inert={drawer && !mobile}
      onKeyDown={event => { if (drawer && mobile && event.key === "Escape") closeMobile() }}>
      <div className="sidebar-brand"><Brand/><IconButton ref={mobileClose}
        label={drawer ? "Close navigation" : collapsed ? "Expand sidebar" : "Collapse sidebar"}
        aria-expanded={drawer ? undefined : !collapsed} aria-controls="workspace-sidebar"
        onClick={() => drawer ? closeMobile() : setCollapsed(!collapsed)}>{drawer ? <X size={17}/> : <PanelLeftClose size={17}/>}</IconButton></div>
      <nav aria-label="Workspace navigation">
        <NavigationLens page={page} compact={collapsed && !drawer} open={!drawer || mobile}/>
        {sections.map(group => <div className="nav-group" key={group.label}>
        <h2>{group.label}</h2>{group.items.filter(item => nav.includes(item)).map(item => <a key={item.id} href={href(item)} className={page === item.id ? "active" : ""}
          aria-label={item.name} aria-current={page === item.id ? "page" : undefined} title={item.name} onClick={event => {
            if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && event.button === 0) { event.preventDefault(); go(href(item)); if (drawer) closeMobile() }
          }}><item.icon size={17}/><span>{item.name}</span></a>)}
      </div>)}</nav>
      <div className="sidebar-foot"><span className={"dot " + (busy ? "orange" : "green")}/><span>{busy ? "Analysis running" : "Workspace ready"}</span></div>
    </aside>
    {drawer && mobile && <m.button {...reveal} className="mobile-scrim" aria-label="Close navigation overlay" onClick={closeMobile}/>}
    <div className="app-right">
      <header className="app-bar">
        <div className="row"><span className="mobile-menu"><IconButton ref={mobileTrigger} label="Open navigation"
          aria-expanded={mobile} aria-controls="workspace-sidebar" onClick={() => setMobile(true)}><Menu size={19}/></IconButton></span><Crumbs label={section?.name ?? "Workspace"}/></div>
        <div className="scope-controls row" role="group" aria-label="Repository scope">
            <label className="scope-select"><GitBranch size={15}/><select aria-label="Select repository" value={repo?.id || ""} onChange={event => choose(event.target.value)}>
              {!repos.length && <option value="">No repository</option>}{repos.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
            <select aria-label="Select snapshot revision" value={snapshot?.id ?? ""} onChange={event => { if (repo) choose(repo.id, event.target.value) }}>
              {!snapshot && <option value="" disabled>{wrongRevision ? "Revision unavailable" : "No revision"}</option>}
              {repo?.snapshots.map(item => <option key={item.id} value={item.id}>{item.branch} · {item.revision.slice(0, 8)}</option>)}
            </select>
        </div>
        <div className="workspace-controls row">
          <button className="search-control" onClick={() => setCommand(true)} aria-label="Global search" title="Search workspace (Ctrl+K)"><Search size={16}/><span>Search</span><kbd>Ctrl K</kbd></button>
          <ThemeToggle dark={dark} setTheme={setTheme}/>
          <IconButton label="Notifications" onClick={() => showNotifications(true)}><Bell size={17}/></IconButton>
          <div className="profile" onKeyDown={event => {
            if (profile && event.key === "Escape") { showProfile(false); profileTrigger.current?.focus() }
          }}>
            <button ref={profileTrigger} aria-label="Profile menu" aria-expanded={profile} className="profile-toggle" onClick={() => showProfile(!profile)}>
              <span className="avatar">{user.name.slice(0, 2).toUpperCase()}</span><ChevronDown size={13}/>
            </button>
            {profile && <m.div className="profile-menu" {...reveal}><b>{user.name}</b><small>{user.demo ? "Demo session" : user.email}</small>
              <NavLink to="/app/settings"><SettingsIcon size={15}/> Settings</NavLink>
              <button onClick={signOut} disabled={exit.busy}><LogOut size={15}/> Sign out</button></m.div>}
          </div>
        </div>
      </header>
      <main className="workspace-content" id="page-main" tabIndex={-1}>
        {user.demo && <div className="demo-notice"><Flag tone="purple">DEMO DATA</Flag><span>Isolated checkout-service workspace</span>
          {import.meta.env.VITE_REGISTRATION_MODE !== "disabled" &&
            <NavLink className="text-link" to="/register">Use your own repository <ArrowRight size={14}/></NavLink>}</div>}
        {repoData.error && <ErrorBox message={repoData.error} retry={repoData.refresh}/>}
        {exit.error && <ErrorBox message={exit.error}/>}
        <Suspense fallback={<Loading label="Loading workspace page"/>}>
          <m.div key={page} className="workspace-page" {...reveal}>{content}</m.div>
        </Suspense>
      </main>
    </div>
    {command && <CommandPalette nav={nav} graph={graph} close={() => setCommand(false)}/>}
    {notifications && <Dialog title="Analysis notifications" onClose={() => showNotifications(false)}>
      <div className="record-list">{repos.some(item => item.job) ? repos.filter(item => item.job).map(item =>
        <div className="record" key={item.id}><span className="dot cyan"/><div className="record-main"><b>{item.name}</b><small>{item.job?.stage} · {utc(item.job?.created)}</small></div></div>) :
        <Empty title="No analysis notifications"/>}</div>
    </Dialog>}
    <Toast message={toast}/>
  </div>
}
