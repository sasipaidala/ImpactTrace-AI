import { useState } from "react"
import { ArrowRight, FileText, Sparkles, Trash2 } from "lucide-react"
import { GeminiAccessHint, type AiAccess } from "./GeminiAccess"
import { Orbit } from "./Orbit"
import type { ExplanationContext } from "./ContextExplanation"
import { SemanticPanel, type Semantic } from "./SemanticPanel"
import { SplitConfirm } from "./SplitConfirm"
import { DownloadButton } from "./Transfers"
import { api, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import type { Repo, Report, Snapshot } from "./types"
import { Button, CodeLink, Dialog, Empty, ErrorBox, Flag, Heading, Hint, Loading, NavLink, Panel, utc } from "./ui"

type Evidence = { id: string; path: string; line: number | null; end: number | null; description: string }
type Answer = { answer: string; engine: string; model: string | null; notice: string; semantic?: Semantic; evidence: Evidence[] }
const examplePrompts = ["How does the checkout work?", "What causes the observed failure?", "Which components depend on pricing?", "Explain the change risk."]

export function Assistant({ snapshot, repo, query }: { snapshot: Snapshot; repo: Repo; query: URLSearchParams }) {
  const [question, setQuestion] = useState(query.get("q") || "")
  const [asked,setAsked] = useState("")
  const [external, setExternal] = useState(false)
  const ai = useRemote<AiAccess>(repo.private ? null : "/ai-access")
  const [answer, setAnswer] = useState<Answer | null>(null)
  const action = useAction()
  const component = query.get("component")
  const analysis = query.get("analysis")
  const area = query.get("area")
  const context: ExplanationContext | undefined = component ? { area: "architecture", component }
    : analysis && (area === "impact" || area === "simulation" || area === "pull-request" || area === "incident")
      ? { area, id: analysis } : undefined
  return <div className="page-stack">
    <Heading title="Engineering assistant">Ask about components, dependency paths, impacts and incident evidence in the selected revision.</Heading>
    <Panel title="Ask about this repository" action={<div className="feature-icon purple"><Sparkles size={19}/></div>}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        void action.run(async () => {
          const response=await api<Answer>("/assistant/" + snapshot.id,
            payload({ question, context, external: external && ai.data?.status === "ready" }))
          setAsked(question)
          setAnswer(response)
        })
        setExternal(false)
      }}>
        <div className="row wrap">{examplePrompts.map(text => <Button key={text} type="button" onClick={() => setQuestion(text)}>{text}</Button>)}</div>
        {context && <Flag>Selected {component ? "component" : "analysis"}</Flag>}
        <label>Your question<textarea value={question} onChange={event => setQuestion(event.target.value)} rows={4} maxLength={1000} required placeholder="Which API routes are affected by the pricing change?"/></label>
        {!repo.private && ai.data?.status !== "ready" && <GeminiAccessHint access={ai.data ?? undefined}/>}
        {!repo.private && ai.data?.status === "ready" && <label className="row checkbox"><input type="checkbox" checked={external} onChange={event => setExternal(event.target.checked)}/>
          Let Gemini analyze the selected topic and anonymous facts when semantic generation is available.</label>}
        {repo.private && <Hint>This repository uses the local evidence engine.</Hint>}
        {action.error && <ErrorBox message={action.error}/>}
        <Button variant="primary" disabled={action.busy}><Sparkles size={16}/>{action.busy ? "Analyzing evidence…" : "Ask assistant"}</Button>
      </form>
    </Panel>
    {answer?.semantic && <SemanticPanel result={answer.semantic} snapshot={snapshot.id}/>}
    {answer && <Panel title="Evidence summary" caption={answer.model ?? "From the selected snapshot and recorded evidence"}
      action={<Flag tone={answer.engine === "Gemini" ? "purple" : "cyan"}>{answer.engine === "Gemini" ? "Gemini-ranked evidence" : "Local evidence"}</Flag>}><div className="panel-body form">
      {answer.notice && <Hint>{answer.notice}</Hint>}<p className="answer-text">{answer.answer}</p>
      {answer.evidence.length>0&&<div className="evidence-fan">
        <strong>{asked}</strong>
        <div className="row wrap">{answer.evidence.map((item,i)=><button key={item.id} className="button small"
          onClick={()=>document.getElementById("reference-"+i)?.focus()}>{item.path || item.id}{item.line?" · "+item.line:""}</button>)}</div>
      </div>}
      <h3>Source references</h3>
      {answer.evidence.map((item,i) => <div tabIndex={-1} id={"reference-"+i} className="inline-finding" key={item.id}>
        {item.path ? <CodeLink path={item.path} line={item.line ?? undefined} snapshot={snapshot.id}/> : <code>{item.id}</code>}
        <p>{item.description}</p>
        {item.path && <NavLink to={"/app/architecture?" + new URLSearchParams({ snapshot: snapshot.id, scope: "symbols", path: item.path })}
          className="text-link">Inspect file dependencies</NavLink>}
      </div>)}
    </div></Panel>}
  </div>
}

const reportKinds = ["architecture", "dependencies", "impact", "pull-request", "incident", "combined"]
function Bars({ values }: { values: Record<string, number> }) {
  const max = Math.max(1, ...Object.values(values))
  if (!Object.values(values).some(Boolean)) return <p className="muted">No records in the current scope.</p>
  return <div className="bar-chart" aria-label="Distribution chart">{Object.entries(values).map(([name, value]) =>
    <div key={name}><span>{name}</span><div className="bar-track"><div className="bar-fill" style={{ width: Math.round(value / max * 100) + "%" }}/></div><b>{value}</b></div>
  )}</div>
}

export function Reports({ snapshot, query, notify }: { snapshot: Snapshot; query: URLSearchParams; notify: (value: string) => void }) {
  const reportData = useRemote<Report[]>("/reports/" + snapshot.id)
  const proposed = query.get("kind") || "combined"
  const [kind, setKind] = useState(reportKinds.includes(proposed) ? proposed : "combined")
  const [previewId, setPreview] = useState("")
  const [deleteId, setDelete] = useState("")
  const preview = useRemote<Report & { sections: [string, string[], Record<string, number>?][] }>(previewId ? "/report/" + previewId + "?format=json" : null)
  const generate = useAction()
  const pdf = (id: string, label: string, disabled = false) => <DownloadButton key={id} label={label}
    disabled={disabled} path={"/report/" + id} filename={"ImpactTrace-" + id.slice(0, 8) + ".pdf"}/>
  return <div className="page-stack"><Heading title="Engineering reports">Create and export evidence from the selected repository revision.</Heading>
    <Panel title="Generate report" caption={snapshot.branch + " · " + snapshot.revision.slice(0, 8)}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        const includeAi = new FormData(event.currentTarget).has("include_ai")
        void generate.run(async () => {
          const next = await api<Report>("/reports/" + snapshot.id, payload({
            kind, analysis_id: query.get("analysis"), incident_id: query.get("incident"), include_ai: includeAi,
          }))
          reportData.refresh()
          setPreview(next.id)
          notify("Report generated")
        })
      }}>
        <label>Report type<select value={kind} onChange={event => setKind(event.target.value)}>
          {reportKinds.map(item => <option key={item} value={item}>{item.replace("-", " ")}</option>)}
        </select></label>
        {query.has("analysis") && <Flag>Linked change analysis</Flag>}{query.has("incident") && <Flag>Linked incident</Flag>}
        <label className="row checkbox"><input name="include_ai" type="checkbox"/>Include saved eligible Gemini interpretations for this snapshot</label>
        {generate.error && <ErrorBox message={generate.error}/>}
        <Button variant="primary" disabled={generate.busy}>{generate.busy ? <Orbit/> : <FileText size={16}/>}{generate.busy ? "Assembling evidence…" : "Generate report"}</Button>
      </form>
    </Panel>
    <Panel title="Saved reports" action={<NavLink className="text-link"
      to={"/app/architecture?" + new URLSearchParams({ snapshot: snapshot.id, scope: kind === "dependencies" ? "symbols" : "modules" })}>
      Open Architecture Intelligence <ArrowRight size={15}/></NavLink>}>
      {reportData.loading && <Loading/>}{reportData.error && <ErrorBox message={reportData.error} retry={reportData.refresh}/>}
      {reportData.data && (reportData.data.length ? <div className="record-list">{reportData.data.map(item => <div className="record report-row" key={item.id}>
        <div className="feature-icon cyan"><FileText size={17}/></div><div className="record-main"><b>{item.title}</b><small>{utc(item.created)}</small></div>
        <Button onClick={() => setPreview(item.id)}>Preview</Button>{pdf(item.id, "PDF")}
        <Button variant="danger" aria-label={"Delete " + item.title} onClick={() => setDelete(item.id)}><Trash2 size={16}/></Button>
      </div>)}</div> : <Empty title="No reports in this revision"/>)}
    </Panel>
    {previewId && <Dialog title={preview.data?.title ?? "Report preview"} onClose={() => setPreview("")}>
      {preview.loading && <Loading/>}{preview.error && <ErrorBox message={preview.error} retry={preview.refresh}/>}
      {preview.data && <div className="report-preview">{preview.data.sections.map(([title, values, chart]) => <section key={title}><h3>{title}</h3>
        {chart && Object.keys(chart).length > 0 && <Bars values={chart}/>}
        <ul className="plain-list">{values.map((line, index) => <li key={index}>{line}</li>)}</ul></section>)}</div>}
      {pdf(previewId, "Download PDF", !preview.data)}
    </Dialog>}
    {deleteId && <SplitConfirm subject="report" onClose={() => setDelete("")}
      detail={"The saved report “" + (reportData.data?.find(item => item.id === deleteId)?.title ?? "Selected report") + "” will be permanently removed."}
      onConfirm={async () => {
        await api("/report/" + deleteId, { method: "DELETE" })
        reportData.refresh()
        notify("Report deleted")
      }}/>}
  </div>
}

export function Administration() {
  const audit = useRemote<{ id: string; action: string; created: string }[]>("/admin/audit")
  return <div className="page-stack"><Heading title="Administration">Review the latest 100 audit events.</Heading>
    <Panel title="Audit log">
      {audit.loading && <Loading label="Loading audit log"/>}
      {audit.error && <ErrorBox message={audit.error} retry={audit.refresh}/>}
      {audit.data && (audit.data.length ? <div className="record-list">{audit.data.map(entry =>
        <div key={entry.id} className="record"><b>{entry.action}</b><small>{utc(entry.created)}</small></div>
      )}</div> : <Empty title="No audit events recorded"/>)}
    </Panel>
  </div>
}

export function Help() {
  return <div className="page-stack"><Heading title="Help and documentation">Common workflows and how to interpret the evidence.</Heading>
    <div className="split">
      <Panel title="Start with a repository"><div className="panel-body form"><p>Connect a public GitHub repository, authorize a private repository with a read-scoped token, or upload a supported source ZIP. Build a new snapshot when the revision changes.</p>
        <NavLink to="/app/repositories" className="text-link">Open repositories <ArrowRight size={15}/></NavLink></div></Panel>
      <Panel title="Investigate a failure"><div className="panel-body form"><p>Upload logs while the deployed revision is selected. Open a grouped incident, verify matching frames and inspect the commits touching those files.</p>
        <NavLink to="/app/logs" className="text-link">Open log explorer <ArrowRight size={15}/></NavLink></div></Panel>
    </div>
    <Panel title="Architecture Intelligence"><div className="panel-body form">
      <p>Use Modules for structure, Symbols for individual dependencies, or API map for endpoints and their direct links. Choose Grid or Hierarchy independently. Open a component to inspect source evidence and follow paths. Export either report from the same workspace.</p>
      <NavLink to="/app/architecture?scope=symbols&layout=grid" className="text-link">Explore dependencies <ArrowRight size={15}/></NavLink>
    </div></Panel>
    <Panel title="Useful shortcuts and evidence limits"><div className="panel-body faq">
      <details><summary>How do I navigate quickly?</summary><p>Press Ctrl+K or Cmd+K to open global search. Search screens or symbols in the selected snapshot.</p></details>
      <details><summary>What does a dashed graph edge mean?</summary><p>A recognizable code pattern supports an inferred relationship. Inspect the linked source line to see the evidence.</p></details>
      <details><summary>Where do incident timestamps come from?</summary><p>Log timestamps are normalized to UTC. An unzoned timestamp is treated as UTC and labeled in the record details.</p></details>
      <details><summary>Does ImpactTrace run the source code?</summary><p>The analyzer reads source and builds syntax trees for Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++. Proposed edits are analyzed as text in a temporary working copy.</p></details>
    </div></Panel>
  </div>
}
