import { useCallback, useLayoutEffect, useMemo, useState } from "react"
import { ContextExplanation } from "./ContextExplanation"
import * as m from "motion/react-m"
import { ArrowRight, FileDown, GitFork, LayoutGrid, Network, Maximize, Search } from "lucide-react"
import { RepoMindAnalytics } from "./AnalyticsPanels"
import { GraphView } from "./GraphView"
import { kinds } from "./graph-appearance"
import { moduleGraph, type Layout } from "./graph-model"
import { initialView, apiModel, twoHops, type Scope, type GraphMemory, type View } from "./architecture-view"
import { useRemote } from "./hooks"
import type { Edge, Graph, Node, Source } from "./types"
import { Button, CodeLink, Dialog, Disclosure, ErrorBox, Empty, Flag, Heading, NavLink, Panel } from "./ui"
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

function Relations({ entries, incoming, choose, snapshot }: {
  entries: Edge[]; incoming: boolean; choose: (id: string) => void; snapshot: string
}) {
  const [count, setCount] = useState(6)
  if (!entries.length) return <p className="muted">No matching links in this view.</p>
  return <>
    <ul className="relation-list">{entries.slice(0, count).map((edge, index) => {
      const target = incoming ? edge.source : edge.target
      return <li key={index}>
        <button className="bare" onClick={() => choose(target)}>
          <span>{incoming ? "←" : "→"} {target}</span><Flag>{edge.endpoint ? "HTTP · " + edge.endpoint : edge.kind}</Flag>
        </button>
        <NavLink className="relation-proof" to={"/app/code?" + new URLSearchParams({ path: edge.path, line: String(edge.line), snapshot })}>
          {edge.certainty === "static" ? "Resolved" : edge.certainty === "inferred" ? "Inferred" : "Unverified"} · {edge.path}:{edge.line}
        </NavLink>
        <ContextExplanation snapshot={snapshot} title="Explain this dependency"
          context={{ area: "dependencies", component: edge.source, peer: edge.target }}/>
      </li>
    })}</ul>
    {entries.length > count && <Button onClick={() => setCount(count + 12)}>Show more links</Button>}
  </>
}

export function Architecture({ graph, memory, query }: { graph: Graph; memory: GraphMemory; query: URLSearchParams }) {
  const reveal = useReveal()
  const snapshot = graph.snapshot.id
  // Only an opaque handle goes into browser history. Filters and component IDs stay in memory.
  const [entry] = useState(() => history.state?.graphEntry ?? crypto.randomUUID())
  const entryKey = snapshot + ":" + entry
  const [view, setView] = useState(() => memory.get(entryKey) ?? initialView(query, memory, snapshot))
  const { scope, layout, expanded, minimapCollapsed, minimapEnlarged, search, selected } = view
  const [language, setLanguage] = useState("all")
  const [cycle, setCycle] = useState<string[]>([])
  const [exportsOpen, setExportsOpen] = useState(false)
  const update = (patch: Partial<View>) => setView(old => ({ ...old, ...patch }))
  useLayoutEffect(() => {
    // Only keep UI preferences in the current authenticated workspace. Never persist source or graph data.
    if (history.state?.graphEntry !== entry) history.replaceState({ ...history.state, graphEntry: entry }, "")
    for (const key of [entryKey, snapshot]) {
      memory.delete(key)
      memory.set(key, view)
      if (memory.size > 16) memory.delete(memory.keys().next().value!)
    }
  }, [entry, entryKey, memory, snapshot, view])
  const modules = useMemo(() => moduleGraph(graph.nodes, graph.edges), [graph])
  const apis = useMemo(() => apiModel(graph), [graph])
  const model = scope === "modules" ? modules : scope === "apis" ? apis : graph
  const kindsAvailable = useMemo(() => [...new Set(graph.nodes.map(node => node.kind))], [graph])
  const relations = useMemo(() => [...new Set(model.edges.map(edge => edge.kind))], [model])
  const kind = scope === "symbols" && kindsAvailable.includes(view.kind) ? view.kind : "all"
  const edgeType = relations.includes(view.edgeType) ? view.edgeType : "all"
  const filter = search.trim().toLowerCase()
  const matched = useMemo(() => model.nodes.filter(node => (kind === "all" || node.kind === kind)
    && (language === "all" || language === (node.language ?? "Python"))
    && (!filter || (node.id + " " + node.path + " " + node.label).toLowerCase().includes(filter))), [model, kind, filter, language])
  const pageSize = expanded ? 100 : 32
  const focus = matched.findIndex(node => node.id === selected)
  const chunk = focus >= 0 ? Math.floor(focus / pageSize) : Math.max(0, Math.min(view.chunk, Math.ceil(matched.length / pageSize) - 1))
  const visible = useMemo(() => matched.slice(chunk * pageSize, (chunk + 1) * pageSize), [matched, chunk, pageSize])
  const edges = useMemo(() => edgeType === "all" ? model.edges : model.edges.filter(edge => edge.kind === edgeType), [model, edgeType])
  const highlighted = useMemo(() => new Set(cycle), [cycle])
  const selectNode = useCallback((node: Node) => setView(old => ({ ...old, selected: node.id })), [])
  const minimap = useMemo(() => ({
    collapsed: minimapCollapsed, enlarged: minimapEnlarged,
    toggleVisibility: () => setView(old => ({ ...old, minimapCollapsed: !old.minimapCollapsed })),
    toggleSize: () => setView(old => ({ ...old, minimapEnlarged: !old.minimapEnlarged })),
  }), [minimapCollapsed, minimapEnlarged])
  const connected = useMemo(() => new Set(edges.map(edge => edge.source)), [edges])
  const selection = focus >= 0 ? matched[focus] : visible.find(node => connected.has(node.id)) ?? visible[0]
  const cameraKey = JSON.stringify([scope, layout, chunk, expanded, filter, kind, edgeType, language])
  const evidence = useMemo(() => ({
    incoming: edges.filter(edge => edge.target === selection?.id),
    outgoing: edges.filter(edge => edge.source === selection?.id),
  }), [edges, selection])
  const paths = useMemo(() => selection && scope !== "modules" ? twoHops(selection.id, edges) : [], [selection, edges, scope])
  const snippet = useRemote<Source>(selection ? "/sources/" + snapshot + "?path=" + encodeURIComponent(selection.path) : null)
  function changeScope(next: Scope) {
    const target = next === "modules" ? modules : next === "apis" ? apis : graph
    const id = selection?.id
    const keep = !!selection && target.nodes.some(node => node.id === id)
    const preferred = target.nodes.find(node => node.id === selected)
    update({ scope: next, chunk: 0, kind: keep && kind !== "all" && selection.kind !== kind ? "all" : view.kind, selected: preferred?.id ?? (keep ? id : selected),
      edgeType: target.edges.some(edge => edge.kind === edgeType) ? edgeType : "all" })
    setCycle([])
  }
  function choose(id: string) {
    if (!model.nodes.some(node => node.id === id)) return
    if (!matched.some(node => node.id === id)) setLanguage("all")
    update(matched.some(node => node.id === id) ? { selected: id } : { selected: id, kind: "all", search: "", chunk: 0 })
  }
  return <div className="page-stack">
    <Heading title="Architecture Intelligence" action={
      <Button className="optic" onClick={() => setExportsOpen(true)} aria-haspopup="dialog"><FileDown size={16}/>Export report</Button>
    }>Explore resolved and inferred relationships at revision <code>{graph.snapshot.revision.slice(0, 8)}</code>.</Heading>
    {graph.coverage && <div className="row wrap graph-caption" aria-label="Analysis coverage">
      <strong>{graph.coverage.analyzed} / {graph.coverage.eligible} files analyzed</strong>
      {Object.entries(graph.coverage.languages).map(([lang,count]) => <Flag key={lang}>{lang} · {count}</Flag>)}
      <span>{graph.coverage.excluded} excluded</span>
      {(graph.coverage.failed > 0 || Object.keys(graph.coverage.unsupported).length > 0 || graph.limited) &&
        <span>Partial analysis · {graph.coverage.failed} files with issues {Object.entries(graph.coverage.unsupported).map(([lang,count]) => " · "+lang+" skipped ("+count+")")}</span>}
    </div>}
    {!!graph.warnings?.length && <Disclosure title={`${graph.warnings.length} parser limitations`}>
      {graph.warnings.slice(0, 25).map((warning, index) => <p key={index}>
        <CodeLink path={warning.path} line={warning.line} snapshot={snapshot}/> {warning.message}
      </p>)}
    </Disclosure>}
    {exportsOpen && <Dialog title="Choose a report" onClose={() => setExportsOpen(false)}>
      <p>Open Reports to generate a PDF for revision <code>{graph.snapshot.revision.slice(0, 8)}</code>. Reports cover the snapshot, independent of canvas filters.</p>
      <div className="row wrap">{["architecture","dependencies"].map(type =>
        <NavLink key={type} className="button optic" to={"/app/reports?kind=" + type + "&snapshot=" + encodeURIComponent(snapshot)}>
          {type === "architecture" ? "Architecture report" : "Dependency report"} <ArrowRight size={15}/>
        </NavLink>)}</div>
    </Dialog>}
    <div className={"architect-grid " + (expanded ? "graph-expanded" : "")}>
      <Panel title="Dependency map" caption={matched.length + " matching components"} action={<Button onClick={() => { update({ expanded: !expanded, selected: selection?.id ?? "", chunk: 0 }) }} aria-pressed={expanded}>
        <Maximize size={16}/>{expanded ? "Shrink" : "Expand"}
      </Button>}>
        <div className="graph-filters">
          <div className="row wrap graph-modes">
            <LiquidTabs<Scope> label="Graph scope" value={scope} onChange={changeScope} options={[
              { value: "modules", label: "Modules" }, { value: "symbols", label: "Symbols" }, { value: "apis", label: "API map" },
            ]}/>
            <LiquidTabs<Layout> label="Node arrangement" value={layout} nativeMenu="Graph layout" onChange={layout => update({ layout })} options={[
              { value: "grid", label: "Grid", icon: <LayoutGrid size={15}/> },
              { value: "hierarchy", label: "Hierarchy", icon: <Network size={15}/> },
            ]}/>
          </div>
          <div className="row wrap">
            <label className="inline-input"><Search size={15}/><input aria-label="Find components" placeholder="Find components…" value={search}
              onChange={event => { update({ search: event.target.value, chunk: 0 }); setCycle([]) }}/></label>
            {graph.coverage && Object.keys(graph.coverage.languages).length > 1 && <select aria-label="Language filter" value={language}
              onChange={event => { setLanguage(event.target.value); update({chunk:0}) }}>
              <option value="all">All languages</option>{Object.keys(graph.coverage.languages).map(lang => <option key={lang}>{lang}</option>)}</select>}
            {scope === "symbols" && <select aria-label="Component type" value={kind} onChange={event => { update({ kind: event.target.value, chunk: 0 }) }}>
              <option value="all">All components</option>{kindsAvailable.map(value => <option key={value}>{value}</option>)}</select>}
            <select aria-label="Relationship type" value={edgeType} onChange={event => update({ edgeType: event.target.value })}>
              <option value="all">All relationships</option>{relations.map(value => <option key={value}>{value}</option>)}</select>

          </div>
        </div>
        {scope === "apis" && <p className="graph-caption">API endpoints and their directly connected components</p>}
        {visible.length ? <GraphView key={[scope, layout, chunk, expanded].join("-")} nodes={visible} edges={edges} selected={selection?.id}
          initialViewport={view.camera?.key === cameraKey ? view.camera.viewport : undefined}
          rememberViewport={viewport => update({ camera: { key: cameraKey, viewport } })}
          onSelect={selectNode} layout={layout} highlighted={highlighted} minimap={minimap}/> : <Empty title="No matching components">Adjust your scope or filters.</Empty>}
        <div className="graph-caption row between wrap"><CompositionKey/>{matched.length > pageSize && <div className="row">
          <Button disabled={chunk === 0} onClick={() => update({ selected: "", chunk: chunk - 1 })}>Previous</Button>
          <span>{chunk + 1} / {Math.ceil(matched.length / pageSize)}</span>
          <Button disabled={(chunk + 1) * pageSize >= matched.length} onClick={() => update({ selected: "", chunk: chunk + 1 })}>Next</Button>
        </div>}</div>
      </Panel>
      <Panel title="Component evidence" caption={"Revision " + graph.snapshot.revision.slice(0, 8)}>
        {selection ? <div className="panel-body evidence-pane">
          <m.div key={selection.id} className="evidence-summary" {...reveal}>
            <Flag tone="purple">{selection.kind} · {selection.language ?? "Python"}</Flag>
            <strong>{selection.id}</strong>
            {selection.signature && <code>{selection.signature}</code>}
          </m.div>
          <CodeLink path={selection.path} line={selection.line} snapshot={snapshot}/>
          {selection.definition === false && <small>Declaration only</small>}
          {selection.locations?.map((location, index) => <p key={index}>
            {location.definition ? "Additional definition" : "Declaration"}{" "}
            <CodeLink path={location.path} line={location.line} snapshot={snapshot}/>
          </p>)}
          {snippet.error && <ErrorBox message={snippet.error} retry={snippet.refresh}/>}
          {snippet.data && (snippet.data.source.trim() ? <CodeBlock start={selection.line}
            content={snippet.data.source.split("\n").slice(selection.line - 1, selection.line + 4).join("\n")}/> :
            <small>This file has no source text.</small>)}
          <div className="row wrap"><NavLink to={"/app/impact?component=" + encodeURIComponent(selection.id) + "&snapshot=" + encodeURIComponent(snapshot)} className="button small"><GitFork size={15}/> Analyze impact</NavLink>
            <NavLink to={"/app/simulator?path=" + encodeURIComponent(selection.path) + "&snapshot=" + encodeURIComponent(snapshot)} className="button small">Simulate edit</NavLink>
            <NavLink to={"/app/assistant?" + new URLSearchParams({ q: "Explain " + selection.id, component: selection.id,
              snapshot })} className="button small">Ask assistant</NavLink></div>
          {scope === "modules" && <small>One source example per module pair and link type.</small>}
          {!evidence.incoming.length && !evidence.outgoing.length && <small>Runtime connections can be missing from static analysis.</small>}
          <h3>Incoming dependencies</h3>
          <Relations key={"in" + selection.id} incoming entries={evidence.incoming} snapshot={snapshot} choose={choose}/>
          <h3>Outgoing dependencies</h3>
          <Relations key={"out" + selection.id} incoming={false} entries={evidence.outgoing} snapshot={snapshot} choose={choose}/>
          {paths.length > 0 && <Disclosure title="Indirect dependencies" className="compact-details" defer>
            <p>Up to 20 two-step paths in this view.</p>
            {paths.map(([first, second]) => <button key={second.target} className="text-link path-link" onClick={() => choose(second.target)}>
              {first.target} → {second.target} · {[first,second].every(e => e.certainty === "static") ? "Resolved" : "Includes inference"}
            </button>)}
          </Disclosure>}
        </div> : <Empty title="Select a component"/>}
      </Panel>
    </div>
    <div className="split">
      <Panel title="Circular dependency paths" caption={graph.metrics.clusters.length + " strongly connected clusters"}>
        <div className="panel-body">{graph.metrics.cycles.length ? graph.metrics.cycles.map(item => <button className="text-link cycle-link" key={item.join("-")}
          onClick={() => { setLanguage("all"); update({ scope: "modules", chunk: 0, search: "", kind: "all", edgeType: "all", selected: item[0] }); setCycle(item) }}>{item.join(" → ")}</button>) :
          <p className="muted">No cycles found in the resolved module graph.</p>}</div>
      </Panel>
      <Panel title="Analysis evidence limits" caption={graph.unresolved.length + " sampled unresolved references"}>
        <div className="panel-body"><p className="muted">Dynamic references can be missing. An isolated module may still be used at runtime.</p>
          {graph.limited && <Flag tone="orange">Graph limit reached</Flag>}
          {graph.issues.map(issue => <div key={issue.path + issue.line}><CodeLink path={issue.path} line={issue.line}/> {issue.message}</div>)}
          {graph.unresolved.length > 0 && <Disclosure className="compact-details" title="Inspect unresolved references">
            <ul className="plain-list">{graph.unresolved.slice(0, 35).map((item, index) =>
              <li key={index}><CodeLink path={item.path} line={item.line}/> {item.status ?? "unresolved"} · {item.kind} · {item.name}</li>)}</ul></Disclosure>}
        </div>
      </Panel>
    </div>
    <ContextExplanation snapshot={snapshot} title="Explain architecture" context={{ area: "architecture" }}/>
    {selection && <ContextExplanation snapshot={snapshot} title="Explain dependencies" context={{ area: "dependencies", component: selection.id }}/>}
    <RepoMindAnalytics graph={graph}/>
  </div>
}

function CompositionKey() {
  return <div className="key">{Object.entries(kinds).map(([name, color]) =>
    <span key={name}><i style={{ background: color }}/>{name}</span>)}</div>
}
