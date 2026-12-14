import { useState } from "react"
import { LiquidTabs } from "./LiquidTabs"
import { Orbit } from "./Orbit"
import { FileWell } from "./Transfers"
import { Play } from "lucide-react"
import { api, payload } from "./api"
import { RiskHistory } from "./AnalyticsPanels"
import { ImpactResult } from "./ImpactResult"
import { useAction, useRemote } from "./hooks"
import type { Graph, Impact, Snapshot } from "./types"
import { Button, ErrorBox, Heading, Loading, Panel } from "./ui"

export function Changes({ snapshot, graph, query }: { snapshot: Snapshot; graph: Graph; query: URLSearchParams }) {
  const history = useRemote<Impact[]>("/impacts/" + snapshot.id)
  const [mode, setMode] = useState("component")
  const [selected, setSelected] = useState(query.get("component") || graph.nodes[0]?.id || "")
  const [selectionId, selectResult] = useState(query.get("id") || "")
  const [diff, setDiff] = useState("")
  const action = useAction()
  const [patch, setPatch] = useState<File | null>(null)
  const [result, setResult] = useState<Impact | null>(null)
  const latest = result ?? history.data?.find(item => item.id === selectionId) ?? null
  return <div className="page-stack"><Heading title="Impact analysis">Trace how a change can propagate through the selected snapshot.</Heading>
    <Panel title="Analyze a change" caption={"Base " + snapshot.branch + " · " + snapshot.revision.slice(0, 8)}>
      <div className="panel-body">
        <LiquidTabs label="Change source" value={mode} onChange={setMode} disabled={action.busy}
          options={[{ value: "component", label: "Component or file" }, { value: "diff", label: "Git diff" }]}/>
        <form className="form section-gap" onSubmit={event => {
          event.preventDefault()
          void action.run(async () => {
            const next = await api<Impact>("/impacts/" + snapshot.id, payload({ mode, component: selected, diff }))
            setResult(next)
            selectResult(next.id)
            history.refresh()
          })
        }}>
          {mode === "component" ? <label>Changed component<select value={selected} onChange={event => setSelected(event.target.value)} required>
            {graph.nodes.map(node => <option key={node.id} value={node.id}>{node.id} · {node.kind}</option>)}</select></label> : <>
            <label>Unified diff<textarea value={diff} maxLength={250000} rows={6} placeholder="Paste git diff output" onChange={event => { setPatch(null); setDiff(event.target.value) }} required/></label>
            <FileWell label="Git diff file" title="Drop a .diff or .patch here" hint="DIFF, PATCH or TXT · up to 250 KB"
              accept=".diff,.patch,.txt" file={patch} optional disabled={action.busy} onFile={file => {
                if (!file) { setPatch(null); setDiff(""); action.clearError(); return }
                void action.run(async () => {
                  if (file.size > 250000) throw new Error("Choose a diff below 250 KB.")
                  const contents = await file.text()
                  setPatch(file)
                  setDiff(contents)
                })
              }}/>
          </>}
          {action.error && <ErrorBox message={action.error}/>}
          <Button variant="primary" disabled={action.busy || !graph.nodes.length}>{action.busy ? <Orbit/> : <Play size={16}/>}{action.busy ? "Tracing dependencies…" : "Run impact analysis"}</Button>
        </form>
      </div>
    </Panel>
    {!!history.data?.length && <Panel title="Saved analyses"><div className="panel-body"><label>Load analysis <select aria-label="Load saved analysis" value={selectionId}
      onChange={event => { setResult(null); selectResult(event.target.value) }}><option value="">Choose a result</option>
      {history.data.map(item => <option key={item.id} value={item.id}>{item.title} · {item.result.score}/100</option>)}</select></label></div></Panel>}
    {history.error && <ErrorBox message={history.error} retry={history.refresh}/>}
    {latest && <ImpactResult key={latest.id} impact={latest} graph={graph}/>}
    {history.loading && <Loading label="Loading saved risk scores"/>}
    {history.data && <RiskHistory analyses={history.data}/>}
  </div>
}
