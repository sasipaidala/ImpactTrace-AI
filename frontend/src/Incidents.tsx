import { Playback } from "./Playback"
import { ContextExplanation } from "./ContextExplanation"
import { Orbit } from "./Orbit"
import { LogRow } from "./LogRow"
import { useState } from "react"
import { ArrowDownToLine, ArrowRight, CalendarDays, Fingerprint, Upload } from "lucide-react"
import { api, payload } from "./api"
import { IncidentDistributions, IncidentEvidenceCharts } from "./AnalyticsPanels"
import { GraphView } from "./GraphView"
import { useAction, useRemote } from "./hooks"
import type { Graph, Incident, Snapshot } from "./types"
import { Button, CodeLink, Empty, ErrorBox, Flag, Heading, Hint, Loading, NavLink, Panel, utc } from "./ui"

const statuses = ["open", "investigating", "resolved", "archived"]

function Investigation({ item, graph, refresh, notify }: { item: Incident; graph: Graph; refresh: () => void; notify: (value: string) => void }) {
  const status = useAction()
  const [updated, setUpdated] = useState<string | null>(null)
  const [selectedNode, setNode] = useState("")
  const ordered = [...item.records].sort((a, b) => (a.timestamp || "").localeCompare(b.timestamp || ""))
  const [cursor,seek]=useState(0)
  const records=ordered.filter(r=>r.timestamp)
  const event=records[cursor]
  const nodeIds = new Set(item.connections.flatMap(edge => [edge.source, edge.target]))
  const neighbors = graph.nodes.filter(node => nodeIds.has(node.id)).slice(0, 25)
  return <div className="page-stack">
    <Panel title={item.title} caption={item.message} action={<NavLink className="button" to={"/app/reports?kind=incident&incident=" + item.id}><ArrowDownToLine size={16}/> Incident report</NavLink>}>
      <div className="panel-body row wrap between">
        <div className="row wrap"><Flag tone="red">{item.severity}</Flag><Flag>{item.count} matching events</Flag><span className="muted">First seen {utc(item.first)}</span></div>
        <label className="row">Status {status.busy && <Orbit/>}<select aria-label="Incident status" value={updated ?? item.status} disabled={status.busy} onChange={event => {
          const value = event.target.value
          void status.run(async () => {
            const response = await api<Incident>("/incident/" + item.id, payload({ status: value }, "PATCH"))
            setUpdated(response.status)
            refresh()
            notify("Incident status updated")
          })
        }}>{statuses.map(value => <option key={value}>{value}</option>)}</select></label>
      </div>
      {status.error && <ErrorBox message={status.error}/>}
    </Panel>
    <ContextExplanation snapshot={graph.snapshot.id} title="Analyze incident" context={{ area: "incident", id: item.id }}/>
    <NavLink className="text-link" to={"/app/assistant?" + new URLSearchParams({
      snapshot: graph.snapshot.id, area: "incident", analysis: item.id, q: "How should I investigate this incident?",
    })}>Ask assistant about this incident</NavLink>
    <IncidentEvidenceCharts item={item}/>
    <Panel title="Candidate causes" caption="Ranked by traceback and route evidence">
        {item.candidates.length ? <div className="record-list">{item.candidates.map(node => <div className="record" key={node.id}>
          <Flag tone={node.score >= 70 ? "purple" : "cyan"}>{node.score}</Flag><div className="record-main">
            <b>{node.label}</b><small>{node.basis}</small><CodeLink path={node.path} line={node.line}/></div>
        </div>)}</div> : <Empty title="No matched source component"/>}
    </Panel>
    <Panel title="Incident timeline" caption="Observed records and supplied deployment events">
      <div className="record-list">{item.deployments.map((event, index) => <div className="record" key={index}><CalendarDays size={18}/>
        <div className="record-main"><b>{event.label || "Deployment event"}</b><small>{utc(event.timestamp)} · {event.hours_before} hours before the first error</small></div>
        <Flag>Temporal correlation</Flag></div>)}</div>
      {event && records.length>1 && <div className="panel-body">
        <Playback label="events" index={cursor} last={records.length-1} seek={seek}/>
        <p>Observed · {utc(event.timestamp)} · {event.severity} · line {event.line}</p>
        <p className="muted">{event.message}</p>
        {item.evidence.filter(e=>e.record===event.id).map((e,i)=><CodeLink key={i} path={e.path} line={e.line}/>)}
        <small>Ordered timestamped samples, evenly paced. Root causes remain hypotheses.</small>
      </div>}
      {ordered.map(row => <LogRow key={row.id} row={row} graph={graph}/>)}
    </Panel>
    {neighbors.length > 0 && <Panel title="Related dependencies" caption={selectedNode || "Select a symbol to identify it"}>
      <GraphView compact nodes={neighbors} edges={item.connections} selected={selectedNode} onSelect={node => setNode(node.id)}/>
    </Panel>}
    <div className="split">
      <Panel title="Correlated changes" caption="Repository path overlap with observed source evidence">
        <div className="panel-body form">
          {item.commits.length ? item.commits.map(commit => <div className="inline-finding" key={commit.sha}>
            <code>{commit.sha.slice(0, 10)}</code> · {commit.message}<small>{commit.matched_paths?.join(", ")}</small></div>) :
            <p className="muted">No commit has verified path overlap with this incident.</p>}
          {item.impact_reports.map(change => <NavLink className="text-link" key={change.id} to={"/app/impact?id=" + change.id}>{change.title} <ArrowRight size={15}/></NavLink>)}
          <Hint>Correlated events help prioritize investigation. Verify the reproduction before assigning a cause.</Hint>
        </div>
      </Panel>
      <Panel title="Verification steps">
        <div className="panel-body"><ol className="numbered">{item.checks.map(step => <li key={step}>{step}</li>)}</ol>
          {item.missing.map(step => <p className="muted" key={step}>{step}</p>)}</div>
      </Panel>
    </div>
  </div>
}

export function Incidents({ snapshot, graph, query, notify }: { snapshot: Snapshot; graph: Graph; query: URLSearchParams; notify: (value: string) => void }) {
  const [status, setStatus] = useState("")
  const [severity, setSeverity] = useState("")
  const [selected, setSelected] = useState(query.get("id") || "")
  const [offset, setOffset] = useState(0)
  const data = useRemote<Incident[]>("/incidents/" + snapshot.id + "?offset=" + offset + "&status=" + status)
  const filtered = data.data?.filter(item => !severity || item.severity === severity) ?? []
  const item = filtered.find(row => row.id === selected) ?? filtered[0]
  return <div className="page-stack">
    <Heading title="Incident investigation" action={<NavLink to="/app/logs" className="button primary"><Upload size={16}/> Upload logs</NavLink>}>
      Review grouped failures, matched traceback frames and related change evidence.
    </Heading>
    <Panel title="Incident groups" action={<div className="row wrap">
      <select aria-label="Filter incident severity" value={severity} onChange={event => setSeverity(event.target.value)}>
        <option value="">All severities</option><option value="error">Error</option><option value="critical">Critical</option></select>
      <select aria-label="Filter incident status" value={status} onChange={event => { setStatus(event.target.value); setOffset(0) }}>
        <option value="">All statuses</option>{statuses.map(value => <option key={value}>{value}</option>)}</select>
    </div>}>
      {data.loading && <Loading label="Loading incident evidence"/>}{data.error && <ErrorBox message={data.error} retry={data.refresh}/>}
      {data.data && (filtered.length ? <div className="record-list">{filtered.map(row => <button className={"record selectable " + (item?.id === row.id ? "selected" : "")}
        key={row.id} onClick={() => setSelected(row.id)}><div className="feature-icon orange"><Fingerprint size={18}/></div>
        <div className="record-main"><b>{row.title}</b><small>{row.count} events · {utc(row.first)}</small></div>
        <Flag tone={row.status === "resolved" ? "green" : "orange"}>{row.status}</Flag></button>)}</div> : <Empty title="No matching incidents"/>)}
      {(offset > 0 || data.data?.length === 50) && <div className="graph-caption row between"><Button disabled={!offset} onClick={() => setOffset(offset - 50)}>Previous</Button>
        <Button disabled={data.data?.length !== 50} onClick={() => setOffset(offset + 50)}>Next</Button></div>}
    </Panel>
    {data.data && <IncidentDistributions incidents={filtered}/>}
    {item && <Investigation key={item.id} item={item} graph={graph} refresh={data.refresh} notify={notify}/>}
  </div>
}
