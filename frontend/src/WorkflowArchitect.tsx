import { useMemo, useRef, useState } from "react"
import { ContextExplanation } from "./ContextExplanation"
import { api, payload } from "./api"
import { GeminiAccessHint, type AiAccess } from "./GeminiAccess"
import WorkflowDiagram from "./WorkflowDiagram"
import { moduleGraph, type Layout } from "./graph-model"
import { useAction, useRemote } from "./hooks"
import { Playback } from "./Playback"
import type { Edge, Graph, Node } from "./types"
import { Button, CodeLink, ErrorBox, Heading, Loading, NavLink } from "./ui"
import "./workflows.css"

type Ref = { id: string; path: string; line: number; kind: string }
type Candidate = {
  id: string; kind: string; name: string; entry: string
  steps: { component: string; evidence: Ref; signals: Ref[] }[]
  relationships: (Edge & { id: string })[]
}
type Entity = {
  id: string; name: string; evidence: Ref
  columns: { name: string; primary: boolean; unique: boolean | null; nullable: boolean | null; references: string[]; evidence: Ref }[]
}
type Interpretation = {
  status: string; notice?: string; serving_model?: string; cached?: boolean
  result?: { purpose: string; observations: { workflow: string; name: string; summary: string; verification: string; steps?: {component: string; explanation: string}[] }[] }
}
type WorkspaceData = {
  status: string; workflows: Candidate[]; candidate_count: number; entities: Entity[]
  frameworks: { name: string; evidence: Ref }[]
  analytics: { nodes: number; relationships: number; weak_components: number; strong_components: number; cycles: number;
    isolated: number; unresolved_sample: number; kinds: Record<string, number>; betweenness_sample: number; hotspots: { component: string; fan_in: number; fan_out: number; degree_centrality: number; betweenness: number | null; reachable: number }[] }
  request_coverage?: { matched?: number; unsupported?: number; unmatched?: number; ambiguous?: number }
  ai_access?: AiAccess; semantic_available: boolean; interpretation: Interpretation | null
}
const views = [
  ["workflow", "Business Workflow"], ["system", "System Architecture"], ["sequence", "API Sequence"],
  ["data", "Data Flow"], ["database", "Database Relationships"], ["calls", "Function Call Graph"],
] as const
type View = typeof views[number][0]
const signals: Record<string, string> = {
  if: "Conditional", ifexp: "Conditional expression", match: "Pattern match", try: "Exception boundary",
  excepthandler: "Exception handler", raise: "Raise", return: "Return",
}

function databaseGraph(entities: Entity[]) {
  const nodes: Node[] = entities.map(entity => ({
    id: entity.id, label: entity.name, kind: "model", path: entity.evidence.path,
    line: entity.evidence.line, end: entity.evidence.line, module: entity.id,
  }))
  const edges: Edge[] = entities.flatMap(entity => entity.columns.flatMap(column => column.references.flatMap(ref => {
    const [table, field] = ref.split(".")
    const matches = entities.filter(other => other.name === table && other.columns.some(item => item.name === field))
    return matches.length === 1 ? [{
      source: entity.id, target: matches[0].id, kind: "foreign key", certainty: "static",
      path: column.evidence.path, line: column.evidence.line,
    }] : []
  })))
  return { nodes, edges }
}

export default function WorkflowArchitect({ graph }: { graph: Graph }) {
  const snapshot = graph.snapshot.id
  const endpoint = "/workflows/" + snapshot
  const remote = useRemote<WorkspaceData>(endpoint)
  const action = useAction()
  const fullscreenAction = useAction()
  const [view, setView] = useState<View>("workflow")
  const [choice, setChoice] = useState("")
  const [step, setStep] = useState(0)
  const [picked, setPicked] = useState("")
  const [query, setQuery] = useState("")
  const [language, setLanguage] = useState("")
  const [relationship, setRelationship] = useState("")
  const [layout, setLayout] = useState<Layout>("hierarchy")
  const [direction, setDirection] = useState<"horizontal" | "vertical">("horizontal")
  const [spacing, setSpacing] = useState(1)
  const [inspectorWidth, setInspectorWidth] = useState(252)
  const [expandedGroup, setExpandedGroup] = useState("")
  const [filters, showFilters] = useState(false)
  const [componentType, setComponentType] = useState("")
  const [page, setPage] = useState(0)
  const [interpretation, setInterpretation] = useState<Interpretation | null>(null)
  const canvas = useRef<HTMLElement>(null)
  const data = remote.data
  const lookup = useMemo(() => new Map(graph.nodes.map(node => [node.id, node])), [graph.nodes])
  const architecture = useMemo(() => moduleGraph(graph.nodes, graph.edges), [graph.nodes, graph.edges])
  const calls = useMemo(() => graph.edges.filter(edge => edge.kind === "calls" || edge.kind === "service"), [graph.edges])
  const callGraph = useMemo(() => {
    const ids = new Set(calls.flatMap(edge => [edge.source, edge.target]))
    return { nodes: graph.nodes.filter(node => ids.has(node.id)), edges: calls }
  }, [calls, graph.nodes])
  if (!data) return remote.error ? <ErrorBox message={remote.error} retry={remote.refresh}/> : <Loading label="Loading workflow evidence"/>

  const candidates = view === "sequence" || view === "data" ?
    data.workflows.filter(row => row.kind === "api-sequence" || (view === "data" && row.kind === "http-route")) : data.workflows
  const workflow = candidates.find(row => row.id === choice) ?? candidates[0]
  const flow = view === "workflow" || view === "sequence" || view === "data"
  const playbackStep = flow ? workflow?.steps[step] : undefined
  const decisions = view === "workflow" ? (workflow?.steps ?? []).flatMap(row => row.signals
    .filter(item => ["if", "ifexp", "match"].includes(item.kind)).slice(0, 1)
    .map(item => ({ item, parent: row.component, id: "decision/" + item.id }))).slice(0, 12) : []
  const local = flow ? {
    nodes: [...(workflow?.steps.flatMap(row => {
      const node = lookup.get(row.component)
      return node ? [node] : []
    }) ?? []), ...decisions.map(({id, item, parent}) => ({
      id, label: signals[item.kind], kind: "decision", path: item.path, line: item.line,
      end: item.line, module: parent, language: lookup.get(parent)?.language,
    }))],
    edges: [...(workflow?.relationships ?? []), ...decisions.map(({id, item, parent}) => ({
      source: parent, target: id, kind: "condition", certainty: "static", path: item.path, line: item.line,
    }))],
  } : view === "database" ? databaseGraph(data.entities) : view === "calls" ? callGraph : expandedGroup ?
    { nodes: graph.nodes.filter(item => item.module === expandedGroup), edges: graph.edges } : architecture
  const languages = [...new Set(local.nodes.flatMap(node => node.language ? [node.language] : []))].sort()
  const relationships = [...new Set(local.edges.map(edge => edge.kind))].sort()
  const componentTypes = [...new Set(local.nodes.map(node => node.kind))].sort()
  const matched = local.nodes.filter(node => (!componentType || node.kind === componentType) && (!language || node.language === language) &&
    (node.id + " " + node.label).toLowerCase().includes(query.trim().toLowerCase()))
  const pageSize = view === "system" ? 16 : 48
  const visible = matched.slice(page * pageSize, (page + 1) * pageSize)
  const selected = visible.find(node => node.id === (picked || playbackStep?.component)) ?? visible[0]
  const entity = data.entities.find(item => item.id === selected?.id)
  const selectedEvidence = workflow?.steps.find(row => row.component === selected?.id)
  const visibleIds = new Set(local.nodes.map(node => node.id))
  const edges = local.edges.filter(edge => visibleIds.has(edge.source) && visibleIds.has(edge.target)
    && (!relationship || edge.kind === relationship))
  const incident = edges.filter(edge => edge.source === selected?.id || edge.target === selected?.id)
  const unresolved = graph.unresolved.filter(edge => edge.source === selected?.id)
  const activeComponent = playbackStep && lookup.get(playbackStep.component)
  const highlighted = new Set(flow ? workflow?.steps.slice(0, step + 1).map(row => row.component) ?? [] : [])
  const semantic = interpretation ?? data.interpretation
  const semanticWorkflow = semantic?.result?.observations.find(row => row.workflow === workflow?.id)
  const peak = data.analytics.hotspots.find(row => row.component === selected?.id)

  function changeView(next: View) {
    setView(next); setStep(0); setPicked(""); setExpandedGroup(""); setLanguage(""); setRelationship(""); setComponentType(""); setQuery(""); setPage(0)
  }
  function seek(index: number) { setPicked(""); setStep(index) }
  return <div className="page-stack">
    <Heading title="Intelligent Workflow Architect">Static architecture and workflow candidates · <code>{graph.snapshot.revision.slice(0, 12)}</code></Heading>
    <div className="workflow-shell" style={{"--inspector-width": inspectorWidth + "px"} as React.CSSProperties}>
      <aside className="workflow-rail" aria-label="Workflow explorer">
        <label>Diagram<select value={view} onChange={event => changeView(event.target.value as View)}>
          {views.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        {flow && <div className="workflow-list" aria-label="Workflow candidates">
          {candidates.map(row => <button key={row.id} type="button" className="button small"
            aria-pressed={row.id === workflow?.id} onClick={() => { changeView(view); setChoice(row.id) }}>
            {row.name}<small>{row.kind.replaceAll("-", " ")} · {row.steps.length} steps</small>
          </button>)}
        </div>}
        <p>{data.candidate_count} candidate entries{data.candidate_count > data.workflows.length ? " · sample shown" : ""}</p>
        <NavLink className="text-link" to={"/app/architecture?snapshot=" + snapshot}>Dependency Graph</NavLink>
        <NavLink className="text-link" to={"/app/impact?snapshot=" + snapshot}>Change Impact Graph</NavLink>
        <NavLink className="text-link" to={"/app/reports?kind=architecture&snapshot=" + snapshot}>Architecture reports</NavLink>
      </aside>
      <section className="workflow-canvas" aria-label="Workflow canvas" ref={canvas}>
        <div className="workflow-canvas-actions">
          <Button aria-expanded={filters} aria-controls="workflow-filters" onClick={() => showFilters(value => !value)}>Graph filters</Button>
          {expandedGroup && <Button onClick={() => changeView("system")}>All modules</Button>}
          {document.fullscreenEnabled && <Button onClick={() => void fullscreenAction.run(async () => {
            if (document.fullscreenElement) await document.exitFullscreen()
            else await canvas.current?.requestFullscreen()
          })}>Toggle fullscreen</Button>}
        </div>
        <div className="workflow-toolbar" id="workflow-filters" hidden={!filters}>
          <label>Search graph<input type="search" value={query} onChange={event => { setQuery(event.target.value); setPage(0) }}/></label>
          <label>Language<select value={language} onChange={event => { setLanguage(event.target.value); setPage(0) }}>
            <option value="">All</option>{languages.map(item => <option key={item}>{item}</option>)}</select></label>
          <label>Relationship<select value={relationship} onChange={event => setRelationship(event.target.value)}>
            <option value="">All</option>{relationships.map(item => <option key={item}>{item}</option>)}</select></label>
          <label>Component type<select value={componentType} onChange={event => { setComponentType(event.target.value); setPage(0) }}>
            <option value="">All</option>{componentTypes.map(item => <option key={item}>{item}</option>)}</select></label>
          <label>Direction<select value={direction} onChange={event => setDirection(event.target.value as typeof direction)}>
            <option value="horizontal">Left to right</option><option value="vertical">Top to bottom</option></select></label>
          <label>Spacing<select value={spacing} onChange={event => setSpacing(Number(event.target.value))}>
            <option value={1}>Standard</option><option value={1.3}>Roomy</option><option value={1.6}>Wide</option></select></label>
          <label>Layout<select value={layout} onChange={event => setLayout(event.target.value as Layout)}>
            <option value="hierarchy">Hierarchy</option><option value="grid">Grid</option></select></label>
        </div>
        {fullscreenAction.error && <ErrorBox message={fullscreenAction.error}/>}
        {view === "data" && <p>Partial flow · observed request targets and handler references. Payload lineage requires verification.</p>}
        {data.status === "partial" && <p>Partial source analysis. Some parser evidence or relationships were unavailable.</p>}
        {view === "sequence" && !candidates.length && <p>No supported evidence links a client request to a unique
          backend route. This view matches explicit HTTP methods and literal local paths. Runtime URLs,
          request wrappers and external endpoints can be unavailable.</p>}
        {view === "sequence" && !!data.request_coverage?.unsupported &&
          <p>{data.request_coverage.unsupported} request references use dynamic, external or shadowed callees.</p>}
        {view === "sequence" && !!data.request_coverage?.unmatched &&
          <p>{data.request_coverage.unmatched} literal request references lack a matching route.</p>}
        {view === "sequence" && !!data.request_coverage?.ambiguous &&
          <p>{data.request_coverage.ambiguous} request references match multiple possible routes.</p>}
        {visible.length ? <WorkflowDiagram nodes={visible} edges={edges} view={view} layout={layout}
          direction={direction} spacing={spacing} selected={selected?.id} highlighted={highlighted}
          onSelect={node => setPicked(node.id)}/> :
          (view !== "sequence" || candidates.length > 0) &&
          <p className="workflow-empty">{matched.length ? "Choose a different page." : "No supported evidence in this view or filter."}</p>}
        <div className="workflow-toolbar">
          <span>{visible.length} of {matched.length} components</span>
          <small className="workflow-legend"><i/> Confirmed <i/> Inferred</small>
          {matched.length > pageSize && <>
            <Button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous group</Button>
            <Button disabled={(page + 1) * pageSize >= matched.length} onClick={() => setPage(page + 1)}>Next group</Button>
          </>}
        </div>
        {flow && workflow && <>
          <p>Static playback · traversal order is an interpretation of source relationships.</p>
          <Playback key={workflow.id} label="workflow" index={step} last={workflow.steps.length - 1} seek={seek}/>
          {playbackStep && <div className="workflow-step" aria-live="polite">
            <strong>Step {step + 1} of {workflow.steps.length} · {activeComponent?.label ?? playbackStep.component}</strong>
            <span>{semanticWorkflow?.steps?.find(item => item.component === playbackStep.component)?.explanation ??
              (workflow.relationships.find(edge => edge.target === playbackStep.component)?.kind.replaceAll("-", " ") ??
                "Candidate entry point identified from static evidence")}</span>
          </div>}
        </>}
      </section>
      <aside className="workflow-rail" aria-label="Component intelligence">
        <h2>Component intelligence</h2>
        <label className="workflow-inspector-size">Inspector width<input type="range" min={205} max={360} step={5}
          value={inspectorWidth} onChange={event => setInspectorWidth(Number(event.target.value))}/></label>
        {selected ? <>
          <strong>{selected.label}</strong>
          <small>{selected.kind}{selected.language ? " · " + selected.language : ""}</small>
          <CodeLink path={selected.path} line={selected.line} snapshot={snapshot}/>
          {peak && <small>{peak.fan_in} incoming · {peak.fan_out} outgoing graph neighbors · {peak.reachable} reachable</small>}
          {view === "system" && !expandedGroup && selected.kind === "module" &&
            <Button onClick={() => { setExpandedGroup(selected.id); setPage(0); setQuery(""); setComponentType(""); setLanguage("") }}>
              Expand module
            </Button>}
          {!entity && selected.kind !== "decision" && <NavLink className="text-link" to={"/app/impact?" + new URLSearchParams({
            snapshot, component: selected.id,
          })}>Analyze component impact</NavLink>}
          <details><summary>Source evidence · {incident.length + (selectedEvidence?.signals.length ?? 0) + (entity?.columns.length ?? 0)}</summary>
            {selectedEvidence?.signals.map(item => <div key={item.id}>
              {signals[item.kind] ?? item.kind} · <CodeLink path={item.path} line={item.line} snapshot={snapshot}/>
            </div>)}
            {entity?.columns.map(column => <div key={column.name}>
              <CodeLink path={column.evidence.path} line={column.evidence.line} snapshot={snapshot}/> · {column.name}
              {column.primary ? " · PK" : ""}{column.references.length ? " · FK → " + column.references.join(", ") : ""}
            </div>)}
            {incident.slice(0, 12).map((edge, index) => <div key={index}>
              {edge.source === selected.id ? "→ " + edge.target : "← " + edge.source} · {edge.kind} · {edge.certainty}
              <br/><CodeLink path={edge.path} line={edge.line} snapshot={snapshot}/>
            </div>)}
            {!incident.length && !entity && !selectedEvidence?.signals.length && <p>No additional cited links in this view.</p>}
          </details>
          {unresolved.length > 0 && <details><summary>Unresolved references · {unresolved.length}</summary>
            {unresolved.slice(0, 12).map((item, index) => <div key={index}>{item.kind} · {item.name} ·
              <CodeLink path={item.path} line={item.line} snapshot={snapshot}/></div>)}
          </details>}
        </> : <p>Select a component to inspect its evidence.</p>}
        <details><summary>Graph analytics</summary>
          <p>{data.analytics.nodes} nodes · {data.analytics.relationships} relationships</p>
          <p>{data.analytics.weak_components} weak components · {data.analytics.strong_components} strong components</p>
          <p>{data.analytics.cycles} cyclic groups · {data.analytics.isolated} isolated nodes</p>
          <p>{data.analytics.unresolved_sample} sampled unresolved references</p>
          {peak && <p>Degree centrality {peak.degree_centrality} · betweenness {peak.betweenness ?? "unavailable"}
            {data.analytics.betweenness_sample > 0 && <small> ({data.analytics.betweenness_sample} source nodes sampled)</small>}</p>}
          {graph.coverage && <p>{graph.coverage.analyzed} of {graph.coverage.eligible} supported files analyzed</p>}
          {data.frameworks.map(item => <div key={item.name}>{item.name} import · <CodeLink
            path={item.evidence.path} line={item.evidence.line} snapshot={snapshot}/></div>)}
        </details>
        <details><summary>Component and language distribution</summary>
          <div className="workflow-distribution">
            {Object.entries(data.analytics.kinds).map(([kind, count]) => <button type="button" className="button small"
              key={kind} disabled={!componentTypes.includes(kind)} aria-pressed={componentType === kind}
              onClick={() => { setComponentType(componentType === kind ? "" : kind); setPage(0) }}>{kind} <b>{count}</b></button>)}
          </div>
          {Object.entries(graph.coverage?.languages ?? {}).map(([name, count]) =>
            <div key={name}>{name} · {count} files</div>)}
        </details>
        <details><summary>Dependency concentration</summary>
          <ol>{data.analytics.hotspots.slice(0, 8).map(item => <li key={item.component}>
            <button type="button" className="button small" disabled={!visible.some(node => node.id === item.component)}
              onClick={() => setPicked(item.component)}>{lookup.get(item.component)?.label ?? item.component}</button>
            <small> {item.fan_in} incoming · {item.fan_out} outgoing · {item.reachable} reachable</small>
          </li>)}</ol>
        </details>
        {!data.semantic_available && <GeminiAccessHint access={data.ai_access}/>}
        {data.semantic_available && <Button disabled={action.busy || !data.workflows.length}
          onClick={() => void action.run(async () => setInterpretation(await api<Interpretation>(endpoint, payload({ external: true }))))}>
          {action.busy ? "Interpreting…" : semantic?.status === "incomplete" ? "Retry Gemini interpretation" : "Interpret with Gemini"}
        </Button>}
        {action.error && <ErrorBox message={action.error}/>}
        {semantic?.notice && <p role="status">{semantic.notice}</p>}
        {semantic?.result && <details open><summary>{semantic.cached ? "Cached Gemini hypothesis" : "Gemini hypothesis"} {semantic.serving_model ?? ""}</summary>
          <p>{semantic.result.purpose}</p>
          {semanticWorkflow && <><strong>{semanticWorkflow.name}</strong><p>{semanticWorkflow.summary}</p>
            <p>{semanticWorkflow.verification}</p></>}
        </details>}
        {workflow && <ContextExplanation snapshot={snapshot} title="Explain selected workflow"
          context={{ area: "workflow", id: workflow.id }}/>}
        {workflow && selectedEvidence && <ContextExplanation snapshot={snapshot} title="Explain selected workflow step"
          context={{ area: "workflow", id: workflow.id, component: selectedEvidence.component }}/>}
      </aside>
    </div>
  </div>
}
