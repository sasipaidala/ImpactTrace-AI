import { useState } from "react"
import { Activity, ArrowDownToLine, ArrowRight, FileText, Search, Upload } from "lucide-react"
import { api, download, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import type { Graph, Incident, LogRecord, Snapshot } from "./types"
import { Button, Disclosure, Empty, ErrorBox, Heading, Loading, NavLink, Panel } from "./ui"

import { LogRow } from "./LogRow"

type LogResponse = { records: LogRecord[]; offset: number; more: boolean }

export function Logs({ snapshot, graph, demo, notify }: { snapshot: Snapshot; graph: Graph; demo: boolean; notify: (value: string) => void }) {
  const [filters, setFilters] = useState(new URLSearchParams())
  const [page, setPage] = useState(0)
  const path = "/logs/" + snapshot.id
  const filtered = path + "?" + filters.toString()
  const records = useRemote<LogResponse>(filtered + "&offset=" + (page * 50))
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<{ records: number; incidents: Incident[]; truncated: boolean } | null>(null)
  const action = useAction()
  const exportAction = useAction()
  const loaded = (value: typeof result) => {
    setResult(value)
    setPage(0)
    records.refresh()
    notify("Log ingestion complete")
  }
  return <div className="page-stack">
    <Heading title="Log explorer" action={<Button disabled={!records.data?.records.length || exportAction.busy}
      onClick={() => void exportAction.run(async () => { await download(filtered + "&format=csv", "impacttrace-logs.csv"); notify("CSV exported") })}>
      <ArrowDownToLine size={17}/> Export filtered CSV
    </Button>}>Search redacted records, inspect tracebacks and associate events with source.</Heading>
    {exportAction.error && <ErrorBox message={exportAction.error}/>}
    <Panel title="Ingest logs" caption="TXT, LOG, CSV, JSON or JSONL · up to 10 MB"
      action={demo && <Button disabled={action.busy} onClick={() => void action.run(async () => loaded(await api(path + "/sample", payload({}))))}>
        <FileText size={16}/> Ingest sample logs
      </Button>}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        const form = event.currentTarget
        const body = new FormData(form)
        if (file) body.set("file", file)
        const timestamp = String(body.get("deployment_time") || "")
        body.set("deployments", JSON.stringify(timestamp ? [{ timestamp: timestamp + "Z", label: body.get("deployment_label") || "Deployment" }] : []))
        body.delete("deployment_time")
        body.delete("deployment_label")
        void action.run(async () => {
          loaded(await api(path + "/upload", { method: "POST", body }))
          form.reset()
          setFile(null)
        })
      }}>
        <label className="drop-zone" onDragOver={event => event.preventDefault()} onDrop={event => {
          event.preventDefault()
          setFile(event.dataTransfer.files[0] ?? null)
        }}><Upload size={24}/><b>{file?.name || "Drop a UTF-8 log file here"}</b><span>Or choose a file from your computer.</span>
          <input aria-label="Log file" name="file" type="file" accept=".csv,.txt,.log,.json,.jsonl,.ndjson" required={!file}
            onChange={event => setFile(event.target.files?.[0] ?? null)}/></label>
        <Disclosure className="compact-details" title="Add a deployment event">
          <div className="split section-gap"><label>Deployment time (UTC)<input type="datetime-local" name="deployment_time"/></label>
            <label>Deployment label<input name="deployment_label" maxLength={160}/></label></div></Disclosure>
        {action.error && <ErrorBox message={action.error}/>}
        <Button variant="primary" disabled={action.busy}><Upload size={16}/>{action.busy ? "Parsing records…" : "Upload and analyze"}</Button>
      </form>
    </Panel>
    {result && <div className="notice" role="status"><Activity size={17}/><span>Processed {result.records} {result.records === 1 ? "record" : "records"} and found {result.incidents.length} incident {result.incidents.length === 1 ? "group" : "groups"}.
      {result.truncated && " The record cap was reached."}</span><NavLink className="text-link" to="/app/incidents">View incidents <ArrowRight size={15}/></NavLink></div>}
    <Panel title="Log records">
      <form className="filters" onSubmit={event => {
        event.preventDefault()
        const fields = new FormData(event.currentTarget)
        const params = new URLSearchParams()
        for (const [key, value] of fields) if (value) params.set(key, String(value) + (key === "from" || key === "to" ? "Z" : ""))
        setPage(0)
        setFilters(params)
      }}>
        <label>Message or request ID<input name="q" placeholder="Search logs"/></label>
        <label>Severity<select name="severity"><option value="">All levels</option>{["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "TRACE"].map(level => <option key={level}>{level}</option>)}</select></label>
        <label>Exception<input name="exception" placeholder="Exception type"/></label>
        <label>From (UTC)<input type="datetime-local" name="from"/></label><label>To (UTC)<input type="datetime-local" name="to"/></label>
        <Button><Search size={16}/> Filter logs</Button>
      </form>
      {records.error && <ErrorBox message={records.error} retry={records.refresh}/>}
      {records.loading && <Loading/>}
      {records.data && (records.data.records.length ? records.data.records.map(row => <LogRow key={row.id} row={row} graph={graph}/>)
        : <Empty title="No matching logs">Upload a log file or adjust the filters.</Empty>)}
      {records.data && <div className="graph-caption row between"><Button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button><span>Page {page + 1}</span>
        <Button disabled={!records.data.more} onClick={() => setPage(page + 1)}>Next</Button></div>}
    </Panel>
  </div>
}
