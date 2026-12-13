import { useMemo, useState } from "react"
import * as m from "motion/react-m"
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, Boxes, CircleCheck, FileCode2, FolderGit2, GitBranch, Layers3, Network, Plus, Radar, ShieldAlert } from "lucide-react"
import { OverviewAnalytics } from "./AnalyticsPanels"
import { GraphView } from "./GraphView"
import { moduleGraph } from "./graph-model"
import { go, useRemote } from "./hooks"
import type { Graph, Node, Overview, Repo, Snapshot } from "./types"
import { Button, Empty, ErrorBox, Heading, Loading, NavLink, Panel, utc } from "./ui"
import { useReducedWorkspaceMotion, useReveal } from "./workspace-motion"

export function OverviewScreen({ repo, snapshot, graph, graphLoading, graphError, retryGraph, demo, scopeLoading }: {
  repo?: Repo; snapshot?: Snapshot; graph: Graph | null; graphLoading: boolean; graphError: string; retryGraph: () => void;
  demo: boolean; scopeLoading: boolean;
}) {
  const remote = useRemote<Overview>(scopeLoading ? null : "/overview" + (snapshot ? "?snapshot=" + snapshot.id : ""))
  const [node, setNode] = useState<Node | null>(null)
  const reduced = useReducedWorkspaceMotion()
  const reveal = useReveal()
  const stats = remote.data
  const moduleView = useMemo(() => graph && moduleGraph(graph.nodes, graph.edges), [graph])
  const preview = useMemo(() => moduleView?.nodes.slice(0, 12), [moduleView])
  if (scopeLoading) return <Loading label="Loading repository scope"/>
  const top = [
    { name: "Python files", count: stats?.files, icon: FileCode2, tone: "cyan", href: "/app/code", foot: "In the current scope" },
    { name: "Software components", count: stats?.components, icon: Boxes, tone: "purple", href: "/app/architecture", foot: stats && stats.apis + " API endpoints" },
    { name: "Dependencies", count: stats?.dependencies, icon: Network, tone: "signal", href: "/app/architecture?scope=symbols&layout=grid", foot: stats && stats.cycles + " circular paths" },
    { name: "Recorded incidents", count: stats?.incidents, icon: ShieldAlert, tone: "orange", href: "/app/incidents", foot: "From retained log evidence" },
  ]
  return <div className="page-stack">
    <Heading title="Engineering overview" action={<Button variant="primary" onClick={() => go(demo ? "/app/simulator" : "/app/repositories")}>
      {demo ? <GitBranch size={17}/> : <Plus size={18}/>} {demo ? "Simulate a change" : "Connect repository"}
    </Button>}>Explore code structure, review change impact, and investigate failures.</Heading>
    {snapshot && <div className="scope-line"><div className="row"><FolderGit2 size={18}/><b>{repo?.name}</b><span className="scope-divider"/><GitBranch size={15}/><span>{snapshot.branch}</span><code>{snapshot.revision.slice(0, 8)}</code></div>
      <span className="scope-ready"><CircleCheck size={15}/> Snapshot ready</span></div>}
    {remote.error && <ErrorBox message={remote.error} retry={remote.refresh}/>}
    {remote.loading && <Loading label="Loading workspace metrics"/>}
    <section className="stats-grid" aria-label="Snapshot metrics">{top.map(stat => <m.div key={stat.name} className="metric-motion" {...reveal}
      whileHover={reduced ? undefined : { y: -2 }} whileTap={reduced ? undefined : { y: 0 }}><NavLink to={stat.href} className="stat-card">
      <div className="row between"><div className={"feature-icon " + stat.tone}><stat.icon size={19}/></div><ArrowUpRight className="stat-arrow" size={16}/></div>
      <h3>{stat.name}</h3><div className="stat-value">{stat.count?.toLocaleString() ?? <span aria-label="Unavailable">—</span>}</div><p>{stat.foot}</p>
    </NavLink></m.div>)}</section>
    {!snapshot && <Panel><Empty title="Connect a repository to begin" action={<NavLink className="button primary" to="/app/repositories"><Plus size={17}/> Connect a repository</NavLink>}>
      Import Python files from GitHub or a ZIP archive to create an analysis snapshot.
    </Empty></Panel>}
    {snapshot && <div className="dashboard-grid">
      <Panel title="Architecture preview" caption="Module relationships in this revision" action={<NavLink to="/app/architecture?scope=modules" className="button small">Open graph <ArrowUpRight size={15}/></NavLink>}>
        {graphLoading ? <Loading label="Loading module graph"/> : graphError ? <ErrorBox message={graphError} retry={retryGraph}/>
          : moduleView && preview?.length ? <GraphView compact nodes={preview} edges={moduleView.edges}
            selected={node?.id} onSelect={setNode}/> : <Empty title="No resolved modules"/>}
        <div className="graph-caption row between"><span><span className="dot cyan"/> {node ? node.path : "Select a module to inspect"}</span>{node
          ? <NavLink className="text-link" to={"/app/code?path=" + encodeURIComponent(node.path)}>View source <ArrowRight size={14}/></NavLink>
          : moduleView && <span className="muted">{moduleView.nodes.length} modules</span>}</div>
      </Panel>
      <Panel title="Recent activity" caption="Scans, changes and incident groups" action={<Activity size={18} className="muted"/>}>
        {stats?.activity.length ? <ol className="activity-list">{stats.activity.slice(0, 6).map(item => {
          const Icon = item.kind === "scan" ? Layers3 : item.kind === "impact" ? GitBranch : Radar
          const where = item.kind === "scan" ? "/app/history" : item.kind === "impact" ? "/app/impact?id=" + item.id : "/app/incidents?id=" + item.id
          return <li key={item.id}><NavLink to={where} className="activity-row"><span className={"feature-icon " + (item.kind === "incident" ? "orange" : item.kind === "impact" ? "purple" : "cyan")}><Icon size={16}/></span>
            <div><b>{item.title}</b><small>{item.kind} · <time dateTime={item.created}>{utc(item.created)}</time></small></div><ArrowDownRight size={15}/></NavLink></li>
        })}</ol> : stats && <Empty title="No activity yet"/>}
      </Panel>
    </div>}
    {stats && <OverviewAnalytics stats={stats} graph={graph}/>}
  </div>
}
