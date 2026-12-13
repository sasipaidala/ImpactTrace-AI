import { useCallback, useMemo, useState } from "react"
import * as m from "motion/react-m"
import { ArrowRight, GitFork, LayoutGrid, Network, Maximize, Search } from "lucide-react"
import { RepoMindAnalytics } from "./AnalyticsPanels"
import { GraphView } from "./GraphView"
import { kinds } from "./graph-appearance"
import { moduleGraph, type Layout } from "./graph-model"
import { useRemote } from "./hooks"
import type { Edge, Graph, Node, Source } from "./types"
import { Button, CodeLink, Disclosure, Empty, Flag, Heading, NavLink, Panel } from "./ui"
import { LiquidTabs } from "./LiquidTabs"
import { useReveal } from "./workspace-motion"

function tokenize(line: string) {
  return line.split(/(#[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:def|from|import|return|class|async|await|raise|with|for|if|else|None|True|False|in|as|try|except|pass|while|yield)\b|\b\d+(?:\.\d+)?\b)/g)
}

function CodeBlock({ content, start = 1 }: { content: string; start?: number }) {
  return <pre className="source-code"><code>{content.split("\n").map((line, index) => {
    const number = start + index
    return <span key={number} className="code-row">
      <span className="line-number">{number}</span><span>{tokenize(line).map((token, piece) => {
        const type = token.startsWith("#") ? "comment" : /^[\"']/.test(token) ? "string" : /^[0-9]/.test(token) ? "number" : piece % 2 ? "keyword" : ""
        return <span key={piece} className={type}>{token}</span>
      })}</span>
    </span>
  })}</code></pre>
}

function Relations({ entries, selection, choose }: { entries: Edge[]; selection: Node; choose: (id: string) => void }) {
  return entries.length ? <ul className="relation-list">{entries.slice(0, 14).map((edge, index) => {
    const outgoing = edge.source === selection.id
    return <li key={edge.source + edge.target + index}><button className="bare" onClick={() => choose(outgoing ? edge.target : edge.source)}>
      <span>{outgoing ? "→" : "←"} {outgoing ? edge.target : edge.source}</span><Flag>{edge.kind}</Flag>
    </button></li>
  })}</ul> : <p className="muted">No resolved links for this selection.</p>
}

export function Architecture({ graph, dependency, query }: { graph: Graph; dependency: boolean; query: URLSearchParams }) {
  const reveal = useReveal()
  const [scope, setScope] = useState(dependency || query.has("node") ? "symbols" : "modules")
  const [search, setSearch] = useState("")
  const [edgeType, setEdgeType] = useState("all")
  const [kind, setKind] = useState("all")
  const [layout, setLayout] = useState<Layout>(dependency ? "grid" : "hierarchy")
  const [expanded, setExpanded] = useState(false)
  const [minimapCollapsed, setMinimapCollapsed] = useState(false)
  const [minimapEnlarged, setMinimapEnlarged] = useState(false)
  const [chunk, setChunk] = useState(0)
  const [selected, setSelected] = useState(query.get("node") ?? "")
  const [cycle, setCycle] = useState<string[]>([])
  const modules = useMemo(() => moduleGraph(graph.nodes, graph.edges), [graph])
  const model = scope === "modules" ? modules : graph
  const filter = search.toLowerCase()
  const matched = useMemo(() => model.nodes.filter(node => (kind === "all" || node.kind === kind)
    && (scope !== "apis" || node.kind === "api") && (!filter || (node.id + " " + node.path).toLowerCase().includes(filter))),
  [model, kind, scope, filter])
  const pageSize = expanded ? 100 : 32
  const visible = useMemo(() => matched.slice(chunk * pageSize, (chunk + 1) * pageSize), [matched, chunk, pageSize])
  const edges = useMemo(() => edgeType === "all" ? model.edges : model.edges.filter(edge => edge.kind === edgeType), [model, edgeType])
  const highlighted = useMemo(() => new Set(cycle), [cycle])
  const selectNode = useCallback((node: Node) => setSelected(node.id), [])
  const minimap = useMemo(() => ({
    collapsed: minimapCollapsed, enlarged: minimapEnlarged,
    toggleVisibility: () => setMinimapCollapsed(value => !value),
    toggleSize: () => setMinimapEnlarged(value => !value),
  }), [minimapCollapsed, minimapEnlarged])
  const selection = graph.nodes.find(node => node.id === selected) ?? matched[0]
  const links = selection && (selection.kind === "module" ? modules.edges : graph.edges)
  const snippet = useRemote<Source>(selection ? "/sources/" + graph.snapshot.id + "?path=" + encodeURIComponent(selection.path) : null)
  const changeScope = (value: string) => { setScope(value); setKind("all"); setChunk(0) }
  function choose(id: string) {
    setSelected(id)
    if (!visible.some(node => node.id === id)) {
      changeScope(graph.nodes.find(node => node.id === id)?.kind === "module" ? "modules" : "symbols")
      setSearch(id)
    }
  }
  return <div className="page-stack">
    <Heading title={dependency ? "Dependency explorer" : "Architecture intelligence"} action={
      <NavLink className="button" to={"/app/reports?kind=" + (dependency ? "dependencies" : "architecture") + "&snapshot=" + encodeURIComponent(graph.snapshot.id)}>
        {dependency ? "Export dependencies" : "Export architecture"} <ArrowRight size={16}/>
      </NavLink>
    }>Explore resolved and inferred relationships at revision <code>{graph.snapshot.revision.slice(0, 8)}</code>.</Heading>
    <div className={"architect-grid " + (expanded ? "graph-expanded" : "")}>
      <Panel title="Dependency map" caption={matched.length + " matching components"} action={<Button onClick={() => { setExpanded(!expanded); setChunk(0) }} aria-pressed={expanded}>
        <Maximize size={16}/>{expanded ? "Shrink" : "Expand"}
      </Button>}>
        <div className="graph-filters">
          <div className="row wrap graph-modes">
            <LiquidTabs label="Graph scope" value={scope} onChange={changeScope} options={[
              { value: "modules", label: "Modules" }, { value: "symbols", label: "Symbols" }, { value: "apis", label: "API map" },
            ]}/>
            <LiquidTabs<Layout> label="Node arrangement" value={layout} nativeMenu="Graph layout" onChange={setLayout} options={[
              { value: "grid", label: "Grid", icon: <LayoutGrid size={15}/> },
              { value: "hierarchy", label: "Hierarchy", icon: <Network size={15}/> },
            ]}/>
          </div>
          <div className="row wrap">
            <label className="inline-input"><Search size={15}/><input aria-label="Find components" placeholder="Find components…" value={search}
              onChange={event => { setSearch(event.target.value); setChunk(0); setCycle([]) }}/></label>
            {scope === "symbols" && <select aria-label="Component type" value={kind} onChange={event => { setKind(event.target.value); setChunk(0) }}>
              <option value="all">All components</option>{[...new Set(graph.nodes.map(node => node.kind))].map(value => <option key={value}>{value}</option>)}</select>}
            <select aria-label="Relationship type" value={edgeType} onChange={event => setEdgeType(event.target.value)}>
              <option value="all">All relationships</option>{[...new Set(model.edges.map(edge => edge.kind))].map(value => <option key={value}>{value}</option>)}</select>

          </div>
        </div>
        {visible.length ? <GraphView key={[scope, layout, chunk, expanded].join("-")} nodes={visible} edges={edges} selected={selection?.id}
          onSelect={selectNode} layout={layout} highlighted={highlighted} minimap={minimap}/> : <Empty title="No matching components">Adjust your scope or filters.</Empty>}
        <div className="graph-caption row between wrap"><CompositionKey/>{matched.length > pageSize && <div className="row">
          <Button disabled={chunk === 0} onClick={() => setChunk(chunk - 1)}>Previous</Button>
          <span>{chunk + 1} / {Math.ceil(matched.length / pageSize)}</span>
          <Button disabled={(chunk + 1) * pageSize >= matched.length} onClick={() => setChunk(chunk + 1)}>Next</Button>
        </div>}</div>
      </Panel>
      <Panel title="Component evidence" caption="Source location and links">
        {selection ? <div className="panel-body evidence-pane">
          <m.div key={selection.id} className="evidence-summary" {...reveal}>
            <Flag tone="purple">{selection.kind}</Flag>
            <strong>{selection.id}</strong>
            {selection.signature && <code>{selection.signature}</code>}
          </m.div>
          <CodeLink path={selection.path} line={selection.line}/>
          {snippet.data && <CodeBlock start={selection.line} content={snippet.data.source.split("\n").slice(selection.line - 1, selection.line + 4).join("\n")}/>}
          <div className="row wrap"><NavLink to={"/app/impact?component=" + encodeURIComponent(selection.id)} className="button small"><GitFork size={15}/> Analyze impact</NavLink>
            <NavLink to={"/app/simulator?path=" + encodeURIComponent(selection.path)} className="button small">Simulate edit</NavLink>
            <NavLink to={"/app/assistant?q=" + encodeURIComponent("Explain " + selection.id)} className="button small">Ask assistant</NavLink></div>
          <h3>Incoming dependencies</h3><Relations entries={(links ?? []).filter(edge => edge.target === selection.id)} selection={selection} choose={choose}/>
          <h3>Outgoing dependencies</h3><Relations entries={(links ?? []).filter(edge => edge.source === selection.id)} selection={selection} choose={choose}/>
        </div> : <Empty title="Select a component"/>}
      </Panel>
    </div>
    <div className="split">
      <Panel title="Circular dependency paths" caption={graph.metrics.clusters.length + " strongly connected clusters"}>
        <div className="panel-body">{graph.metrics.cycles.length ? graph.metrics.cycles.map(item => <button className="text-link cycle-link" key={item.join("-")}
          onClick={() => { changeScope("modules"); setSearch(""); setCycle(item) }}>{item.join(" → ")}</button>) :
          <p className="muted">No cycles found in the resolved module graph.</p>}</div>
      </Panel>
      <Panel title="Analysis evidence limits" caption={graph.unresolved.length + " sampled unresolved references"}>
        <div className="panel-body"><p className="muted">Dynamic references can be missing. An isolated module may still be used at runtime.</p>
          {graph.limited && <Flag tone="orange">Graph limit reached</Flag>}
          {graph.issues.map(issue => <div key={issue.path + issue.line}><CodeLink path={issue.path} line={issue.line}/> {issue.message}</div>)}
          {graph.unresolved.length > 0 && <Disclosure className="compact-details" title="Inspect unresolved references">
            <ul className="plain-list">{graph.unresolved.slice(0, 35).map((item, index) =>
              <li key={index}><CodeLink path={item.path} line={item.line}/> {item.kind} · {item.name}</li>)}</ul></Disclosure>}
        </div>
      </Panel>
    </div>
    <RepoMindAnalytics graph={graph}/>
  </div>
}

function CompositionKey() {
  return <div className="key">{Object.entries(kinds).map(([name, color]) =>
    <span key={name}><i style={{ background: color }}/>{name}</span>)}</div>
}
