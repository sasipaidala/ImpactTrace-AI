import { useState } from "react"
import { ContextExplanation } from "./ContextExplanation"
import { Playback } from "./Playback"
import { ArrowRight, Save } from "lucide-react"
import { ImpactAnalytics } from "./AnalyticsPanels"
import { GraphView } from "./GraphView"
import { go } from "./hooks"
import type { Graph, Impact } from "./types"
import { CodeLink, Empty, Flag, Hint, NavLink, Panel, utc } from "./ui"

export function DiffView({ diff }: { diff: string }) {
  return <pre className="unified-diff">{diff.split("\n").map((line, index) => <span key={index}
    className={line.startsWith("+") ? "addition" : line.startsWith("-") ? "deletion" : line.startsWith("@@") ? "hunk" : ""}>{line || " "}</span>)}</pre>
}

export function ImpactResult({ impact, graph }: { impact: Impact; graph?: Graph }) {
  const result = impact.result
  const [wave,seek]=useState(result.depth)
  const highlight = new Set([...result.roots, ...result.affected].map(node => node.id))
  const show = graph?.nodes.filter(node => highlight.has(node.id)).slice(0, 35)
  const reached = new Set([...result.roots,...result.affected.filter(n=>n.distance<=wave)].map(n=>n.id))
  const rows = result.affected.slice(0, 80)
  const impactReport = impact.kind === "pull-request" ? "pull-request" : "impact"
  const area = impact.kind === "simulation" ? "simulation" : ["pull-request", "commit", "compare"].includes(impact.kind) ? "pull-request" : "impact"
  const action = { impact: "Explain impact", simulation: "Explain simulated change", "pull-request": "Review changes" }[area]
  return <div className="page-stack">
    <Panel title={impact.title} caption={utc(impact.created)} action={
      <NavLink className="button" to={"/app/reports?kind=" + impactReport + "&analysis=" + impact.id + "&snapshot=" + impact.snapshot_id}><Save size={16}/> Save PDF report</NavLink>}>
      <div className="risk-result">
        <div className={"risk-ring " + result.risk.toLowerCase()} style={{ "--score": result.score + "%" } as React.CSSProperties}><div><strong>{result.score}</strong><small>/ 100</small></div></div>
        <div><Flag tone={result.risk === "High" ? "red" : result.risk === "Moderate" ? "orange" : "green"}>{result.risk} risk</Flag>
          <h3>{result.roots.length} changed · {result.direct + result.indirect} dependent components</h3>
          <p className="muted">{result.direct} direct · {result.indirect} indirect · depth {result.depth}</p>
          <p className="muted">Heuristic indicator of review effort and blast radius.</p></div>
      </div>
    </Panel>
    <ContextExplanation snapshot={impact.snapshot_id} title={action} context={{ area, id: impact.id }}/>
    <NavLink className="text-link" to={"/app/assistant?" + new URLSearchParams({
      snapshot: impact.snapshot_id, area, analysis: impact.id, q: "What should I verify for this change?",
    })}>Ask assistant about this change</NavLink>
    <ImpactAnalytics result={result}/>
    {result.limitations?.map(text => <Hint key={text}>{text}</Hint>)}
    {result.git && <Panel title="Revision comparison" caption={result.git.author ? "Opened by " + result.git.author : undefined}><div className="panel-body">
      <div className="row wrap"><Flag>Base {result.git.base.slice(0, 8)} {result.git.base_branch}</Flag><ArrowRight size={15}/>
        <Flag tone="purple">Head {result.git.head.slice(0, 8)} {result.git.head_branch}</Flag>{result.git.merge_base && <Flag>Merge base {result.git.merge_base.slice(0, 8)}</Flag>}</div>
      <div className="table-scroll section-gap"><table><thead><tr><th>File</th><th>Change</th><th>Added</th><th>Deleted</th></tr></thead>
        <tbody>{result.git.files.slice(0, 100).map(file => <tr key={file.path}><td>{file.path}</td><td>{file.status}</td><td>+{file.additions}</td><td>−{file.deletions}</td></tr>)}</tbody></table></div>
      <p className="muted section-gap">Review checklist: confirm the base revision, inspect contract changes, and run the listed verification steps.</p>
    </div></Panel>}
    {show && show.length > 0 && graph && <Panel title="Propagation map" caption={"Recorded relationships at revision " + graph.snapshot.revision.slice(0, 8) + ". Select a component to inspect its source."}>
      <Playback label="propagation" index={wave} last={result.depth} seek={seek}/>
      <div className="graph-caption" aria-live="polite">{wave===0?"Changed components":wave===1?"Direct dependents":"Through hop "+wave} · {reached.size} reached in the analysis · up to 35 shown</div>
      <GraphView compact nodes={show} edges={graph.edges} highlighted={reached} onSelect={node => go("/app/architecture?" +
        new URLSearchParams({ node: node.id, snapshot: graph.snapshot.id }))}/>
    </Panel>}
    <Panel title="Affected components" caption={result.unresolved + " sampled unresolved references in the base graph"}>
      {result.roots.length || rows.length ? <div className="table-scroll"><table><thead><tr><th>Component</th><th>Reach</th><th>Source</th><th>Dependency path</th></tr></thead>
        <tbody>{result.roots.slice(0, 40).map(node => <tr key={node.id}><td>{node.id}</td><td><Flag tone="purple">Changed</Flag></td>
          <td><CodeLink path={node.path} line={node.line}/></td><td>Change root</td></tr>)}
          {rows.map(node => <tr key={node.id}><td>{node.id}</td><td><Flag tone={node.distance === 1 ? "cyan" : "orange"}>{node.distance === 1 ? "Direct" : "Indirect"}</Flag></td>
            <td><CodeLink path={node.path} line={node.line}/></td><td>{node.chain.join(" → ")}</td></tr>)}</tbody>
      </table></div> : <Empty title="No affected components resolved">Check the source file paths, base revision and diff scope.</Empty>}
    </Panel>
    <div className="split">
      <Panel title="Structural changes"><div className="panel-body">{result.changes.length ? <ul className="plain-list">
        {result.changes.map((item, index) => <li key={item.component + index}><code>{item.component}</code> · {item.change}</li>)}
      </ul> : <p className="muted">No structural differences were recorded for this analysis.</p>}</div></Panel>
      <Panel title="Suggested verification"><ol className="numbered panel-body">{result.checks.map(check => <li key={check}>{check}</li>)}</ol></Panel>
    </div>
    {result.linksAdded && result.linksRemoved && <Panel title="Dependency changes" caption="First 50 changes per direction · static evidence">
      <div className="panel-body">{[["Added",result.linksAdded],["Removed",result.linksRemoved]].map(([title,links]) =>
        <div key={String(title)}><strong>{String(title)}</strong>
          {Array.isArray(links) && links.length ? links.map((row,i) => <p key={i}>{row.join(" → ")}</p>) : " · None resolved"}</div>)}</div>
    </Panel>}
    {result.diff && <Panel title="Unified diff" caption="Sensitive values are redacted."><DiffView diff={result.diff}/></Panel>}
  </div>
}
