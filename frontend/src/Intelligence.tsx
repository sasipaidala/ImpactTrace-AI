import { useState } from "react"
import { ArrowDownToLine, ArrowRight, FileText, Sparkles, Trash2 } from "lucide-react"
import { api, download, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import type { Repo, Report, Snapshot } from "./types"
import { Button, CodeLink, Dialog, Empty, ErrorBox, Flag, Heading, Hint, Loading, NavLink, Panel, utc } from "./ui"

type Evidence = { id: string; path: string; line: number | null; end: number | null; description: string }
type Answer = { answer: string; engine: string; model: string | null; notice: string; evidence: Evidence[] }
const examplePrompts = ["How does the checkout work?", "What causes the observed failure?", "Which components depend on pricing?", "Explain the change risk."]

export function Assistant({ snapshot, repo, query }: { snapshot: Snapshot; repo: Repo; query: URLSearchParams }) {
  const [question, setQuestion] = useState(query.get("q") || "")
  const [external, setExternal] = useState(false)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const action = useAction()
  return <div className="page-stack">
    <Heading title="Engineering assistant">Ask about components, dependency paths, impacts and incident evidence in the selected revision.</Heading>
    <Panel title="Ask about this repository" action={<div className="feature-icon purple"><Sparkles size={19}/></div>}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        void action.run(async () => setAnswer(await api<Answer>("/assistant/" + snapshot.id, payload({ question, external }))))
        setExternal(false)
      }}>
        <div className="row wrap">{examplePrompts.map(text => <Button key={text} type="button" onClick={() => setQuestion(text)}>{text}</Button>)}</div>
        <label>Your question<textarea value={question} onChange={event => setQuestion(event.target.value)} rows={4} maxLength={1000} required placeholder="Which API routes are affected by the pricing change?"/></label>
        {!repo.private && <label className="row checkbox"><input type="checkbox" checked={external} onChange={event => setExternal(event.target.checked)}/>
          Let Gemini rank this request’s evidence using the topic and anonymous facts.</label>}
        {repo.private && <Hint>This repository uses the local evidence engine.</Hint>}
        {action.error && <ErrorBox message={action.error}/>}
        <Button variant="primary" disabled={action.busy}><Sparkles size={16}/>{action.busy ? "Finding evidence…" : "Ask assistant"}</Button>
      </form>
    </Panel>
    {answer && <Panel title="Evidence summary" caption={answer.model ?? "From the selected snapshot and recorded evidence"}
      action={<Flag tone={answer.engine === "Gemini" ? "purple" : "cyan"}>{answer.engine === "Gemini" ? "Gemini-ranked evidence" : "Local evidence"}</Flag>}><div className="panel-body form">
      {answer.notice && <Hint>{answer.notice}</Hint>}<p className="answer-text">{answer.answer}</p>
      <h3>Source references</h3>
      {answer.evidence.map(item => <div className="inline-finding" key={item.id}>
        {item.path ? <CodeLink path={item.path} line={item.line ?? undefined}/> : <code>{item.id}</code>}
        <p>{item.description}</p>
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
  const fileAction = useAction()
  const remove = useAction()
  const getPdf = (id: string) => void fileAction.run(async () => {
    await download("/report/" + id, "ImpactTrace-" + id.slice(0, 8) + ".pdf")
    notify("PDF downloaded")
  })

  return <div className="page-stack"><Heading title="Engineering reports">Create and export evidence from the selected repository revision.</Heading>
    <Panel title="Generate report" caption={snapshot.branch + " · " + snapshot.revision.slice(0, 8)}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        void generate.run(async () => {
          const next = await api<Report>("/reports/" + snapshot.id, payload({
            kind, analysis_id: query.get("analysis"), incident_id: query.get("incident"),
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
        {generate.error && <ErrorBox message={generate.error}/>}
        <Button variant="primary" disabled={generate.busy}><FileText size={16}/>{generate.busy ? "Assembling evidence…" : "Generate report"}</Button>
      </form>
    </Panel>
    <Panel title="Saved reports">
      {reportData.loading && <Loading/>}{reportData.error && <ErrorBox message={reportData.error} retry={reportData.refresh}/>}
      {fileAction.error && <ErrorBox message={fileAction.error}/>}
      {reportData.data && (reportData.data.length ? <div className="record-list">{reportData.data.map(item => <div className="record report-row" key={item.id}>
        <div className="feature-icon cyan"><FileText size={17}/></div><div className="record-main"><b>{item.title}</b><small>{utc(item.created)}</small></div>
        <Button onClick={() => setPreview(item.id)}>Preview</Button><Button onClick={() => getPdf(item.id)} disabled={fileAction.busy}><ArrowDownToLine size={16}/> PDF</Button>
        <Button variant="danger" aria-label={"Delete " + item.title} onClick={() => setDelete(item.id)}><Trash2 size={16}/></Button>
      </div>)}</div> : <Empty title="No reports in this revision"/>)}
    </Panel>
    {previewId && <Dialog title={preview.data?.title ?? "Report preview"} onClose={() => setPreview("")}>
      {preview.loading && <Loading/>}{preview.error && <ErrorBox message={preview.error} retry={preview.refresh}/>}
      {fileAction.error && <ErrorBox message={fileAction.error}/>}
      {preview.data && <div className="report-preview">{preview.data.sections.map(([title, values, chart]) => <section key={title}><h3>{title}</h3>
        {chart && Object.keys(chart).length > 0 && <Bars values={chart}/>}
        <ul className="plain-list">{values.map((line, index) => <li key={index}>{line}</li>)}</ul></section>)}</div>}
      <Button variant="primary" disabled={!preview.data || fileAction.busy} onClick={() => getPdf(previewId)}><ArrowDownToLine size={17}/> Download PDF</Button>
    </Dialog>}
    {deleteId && <Dialog title="Delete this report?" onClose={() => setDelete("")}><div className="form">
      <p>The saved report will be permanently removed.</p>{remove.error && <ErrorBox message={remove.error}/>}
      <Button variant="danger" disabled={remove.busy} onClick={() => void remove.run(async () => {
        await api("/report/" + deleteId, { method: "DELETE" })
        setDelete("")
        reportData.refresh()
        notify("Report deleted")
      })}>Delete report</Button>
    </div></Dialog>}
  </div>
}

export function Help() {
  return <div className="page-stack"><Heading title="Help and documentation">Common workflows and how to interpret the evidence.</Heading>
    <div className="split">
      <Panel title="Start with a repository"><div className="panel-body form"><p>Connect a public GitHub repository, authorize a private repository with a read-scoped token, or upload a Python ZIP. Build a new snapshot when the revision changes.</p>
        <NavLink to="/app/repositories" className="text-link">Open repositories <ArrowRight size={15}/></NavLink></div></Panel>
      <Panel title="Investigate a failure"><div className="panel-body form"><p>Upload logs while the deployed revision is selected. Open a grouped incident, verify matching frames and inspect the commits touching those files.</p>
        <NavLink to="/app/logs" className="text-link">Open log explorer <ArrowRight size={15}/></NavLink></div></Panel>
    </div>
    <Panel title="Useful shortcuts and evidence limits"><div className="panel-body faq">
      <details><summary>How do I navigate quickly?</summary><p>Press Ctrl+K or Cmd+K to open global search. Search screens or symbols in the selected snapshot.</p></details>
      <details><summary>What does a dashed graph edge mean?</summary><p>A recognizable code pattern supports an inferred relationship. Inspect the linked source line to see the evidence.</p></details>
      <details><summary>Where do incident timestamps come from?</summary><p>Log timestamps are normalized to UTC. An unzoned timestamp is treated as UTC and labeled in the record details.</p></details>
      <details><summary>Does ImpactTrace run the source code?</summary><p>The analyzer reads source and parses the Python AST. Proposed edits are analyzed as text in a temporary working copy.</p></details>
    </div></Panel>
  </div>
}
