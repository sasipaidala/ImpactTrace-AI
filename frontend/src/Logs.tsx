import { useState } from "react"
import { ContextExplanation } from "./ContextExplanation"
import { Activity, ArrowRight, FileText, Search } from "lucide-react"
import { FileWell, DownloadButton, UploadButton, useTransfer } from "./Transfers"
import { api, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import type { Graph, Incident, LogRecord, Snapshot } from "./types"
import { Button, Disclosure, Empty, ErrorBox, Heading, Loading, NavLink, Panel } from "./ui"

import { LogRow } from "./LogRow"

type LogResponse = { records: LogRecord[]; offset: number; more: boolean }

function SavedIncidentExplanation({ snapshot }: { snapshot: string }) {
  const incidents = useRemote<Incident[]>("/incidents/" + snapshot)
  const [selected, setSelected] = useState("")
  const active = incidents.data?.find(row => row.id === selected) ?? incidents.data?.[0]
  if (incidents.error) return <ErrorBox message={incidents.error} retry={incidents.refresh}/>
  if (incidents.loading) return <Loading label="Loading recorded incidents"/>
  if (!active) return <p className="muted">No incident groups are available to explain.</p>
  return <div className="panel-body form">
    <label>Recorded incident<select value={active.id} onChange={event => setSelected(event.target.value)}>
      {incidents.data?.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
    </select></label>
    <ContextExplanation snapshot={snapshot} title="Analyze this incident" context={{ area: "incident", id: active.id }}/>
  </div>
}

export function Logs({ snapshot, graph, demo, notify }: { snapshot: Snapshot; graph: Graph; demo: boolean; notify: (value: string) => void }) {
  const [filters, setFilters] = useState(new URLSearchParams())
  const [page, setPage] = useState(0)
  const path = "/logs/" + snapshot.id
  const filtered = path + "?" + filters.toString()
  const records = useRemote<LogResponse>(filtered + "&offset=" + (page * 50))
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<{ records: number; incidents: Incident[]; truncated: boolean } | null>(null)
  const action = useTransfer()
  const sample = useAction()
  const [fileError, setFileError] = useState("")
  const loaded = (value: typeof result) => {
    setResult(value)
    setPage(0)
    records.refresh()
    notify("Log ingestion complete")
  }
  return <div className="page-stack">
    <Heading title="Log explorer" action={<DownloadButton disabled={!records.data?.records.length}
      path={filtered + "&format=csv"} filename="impacttrace-logs.csv" label="Export filtered CSV"/>}>
      Search redacted records, inspect tracebacks and associate events with source.</Heading>
    <Panel title="Ingest logs" caption="TXT, LOG, CSV, JSON or JSONL · up to 10 MB"
      action={demo && <Button disabled={action.busy || sample.busy} onClick={() => void sample.run(async () => {
          action.reset()
          loaded(await api(path + "/sample", payload({})))
        })}>
        <FileText size={16}/> {sample.busy ? "Reading sample…" : "Ingest sample logs"}
      </Button>}>
      <form className="panel-body form" onSubmit={event => {
        event.preventDefault()
        if (!file || sample.busy) return
        sample.clearError()
        const form = event.currentTarget
        const body = new FormData(form)
        body.set("file", file)
        const timestamp = String(body.get("deployment_time") || "")
        body.set("deployments", JSON.stringify(timestamp ? [{ timestamp: timestamp + "Z", label: body.get("deployment_label") || "Deployment" }] : []))
        body.delete("deployment_time")
        body.delete("deployment_label")
        void action.runTransfer(async progress => {
          loaded(await api(path + "/upload", { method: "POST", body, onUpload: progress }))
          form.reset()
          setFile(null)
        })
      }}>
        <FileWell label="Log file" title="Drop a UTF-8 log file here" accept=".csv,.txt,.log,.json,.jsonl,.ndjson"
          hint="TXT, LOG, CSV, JSON or JSONL · up to 10 MB" file={file} disabled={action.busy} errorId={fileError ? "log-error" : undefined}
          onFile={next => {
            action.reset()
            const error = next && !/\.(csv|txt|log|json|jsonl|ndjson)$/i.test(next.name) ? "Choose a supported log file." :
              next && next.size > 10 * 1024 * 1024 ? "Choose a log file up to 10 MB." : ""
            setFileError(error)
            setFile(error ? null : next)
          }}/>
        {fileError && <small id="log-error" className="field-error" role="alert">{fileError}</small>}
        <Disclosure className="compact-details" title="Add a deployment event">
          <div className="split section-gap"><label>Deployment time (UTC)<input type="datetime-local" name="deployment_time"/></label>
            <label>Deployment label<input name="deployment_label" maxLength={160}/></label></div></Disclosure>
        {sample.error && <ErrorBox message={sample.error}/>}
        {action.error && <ErrorBox message={action.error}/>}
        <UploadButton transfer={action} disabled={sample.busy} label="Upload and analyze" processing="File sent · awaiting analysis" success="Logs processed"/>
      </form>
    </Panel>
    {result && <div className="notice" role="status"><Activity size={17}/><span>Processed {result.records} {result.records === 1 ? "record" : "records"} and found {result.incidents.length} incident {result.incidents.length === 1 ? "group" : "groups"}.
      {result.truncated && " The record cap was reached."}</span><NavLink className="text-link" to="/app/incidents">View incidents <ArrowRight size={15}/></NavLink></div>}
    <Disclosure title="Analyze recorded incident evidence" className="compact-details" defer>
      <SavedIncidentExplanation snapshot={snapshot.id}/>
    </Disclosure>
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
