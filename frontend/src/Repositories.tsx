import { useState } from "react"
import { ArrowRight, FolderGit2, Network, Upload } from "lucide-react"
import { api, payload } from "./api"
import { go, useAction, useRemote } from "./hooks"
import type { Repo } from "./types"
import { Button, Dialog, Empty, ErrorBox, FieldError, Flag, Heading, Hint, Loading, NavLink, Panel } from "./ui"

export function Repositories({ repos, demo, onChange, select, notify }: {
  repos: Repo[]; demo: boolean; onChange: () => void; select: (repo: Repo) => void; notify: (message: string) => void;
}) {
  const [mode, setMode] = useState("github")
  const [file, setFile] = useState<File | null>(null)
  const [fieldError, setFieldError] = useState("")
  const [editing, setEditing] = useState<Repo | null>(null)
  const [remove, setRemove] = useState<Repo | null>(null)
  const action = useAction()
  const removal = useAction()
  const retry = useAction()
  const branches = useRemote<string[]>(editing?.origin === "github" && !editing.private ? "/repositories/" + editing.id + "/branches" : null)
  function chooseFile(candidate: File | null) {
    let error = ""
    if (candidate) {
      if (!candidate.name.toLowerCase().endsWith(".zip")) error = "Choose a .zip archive."
      else if (!candidate.size) error = "Choose a ZIP archive that contains files."
      else if (candidate.size > 25 * 1024 * 1024) error = "Choose a ZIP archive up to 25 MB."
    }
    setFile(error ? null : candidate)
    setFieldError(error)
    return !error
  }
  function scan(repo: Repo) {
    setEditing(repo)
    setMode(repo.origin)
    setFile(null)
    setFieldError("")
    document.getElementById("connect-repo")?.focus()
  }

  return <div className="page-stack">
    <Heading title="Repositories">Connect Python projects and keep track of their analyzed revisions.</Heading>
    {demo ? <Hint>Demo data stays in this session. {import.meta.env.VITE_REGISTRATION_MODE === "disabled"
      ? "Repository imports require an authorized developer account."
      : <><NavLink className="text-link" to="/register">Create an account</NavLink> to import a repository.</>}</Hint> :
      <div id="connect-repo" tabIndex={-1}><Panel title={editing ? "Scan another revision" : "Connect a repository"}
        caption={editing?.name ?? "Choose how to import your Python source."}
        action={editing && <Button disabled={action.busy} onClick={() => { setEditing(null); setFile(null); setFieldError("") }}>Cancel rescan</Button>}>
        <div className="panel-body">
          <div className="segments" aria-label="Repository source">
            <button type="button" aria-pressed={mode === "github"} disabled={Boolean(editing) || action.busy} onClick={() => { setMode("github"); setFieldError("") }}>GitHub</button>
            <button type="button" aria-pressed={mode === "upload"} disabled={Boolean(editing) || action.busy} onClick={() => { setMode("upload"); setFieldError("") }}>ZIP upload</button>
          </div>
          <form key={mode + (editing?.id ?? "")} className="form section-gap" noValidate aria-busy={action.busy} onSubmit={event => {
            event.preventDefault()
            const form = event.currentTarget
            const input = form.elements.namedItem(mode === "github" ? "url" : "file") as HTMLInputElement
            if (mode === "github" && !/^https:\/\/github\.com\/[A-Za-z0-9-]{1,39}\/[A-Za-z0-9_.-]{1,100}\/?$/.test(input.value.trim())) {
              setFieldError("Enter a repository URL like https://github.com/owner/repository.")
              input.focus()
              return
            }
            if (mode === "upload" && !file) {
              if (!fieldError) setFieldError("Choose a ZIP archive to start analysis.")
              input.focus()
              return
            }
            const token = form.elements.namedItem("token") as HTMLInputElement | null
            if (token && !token.reportValidity()) return
            setFieldError("")
            const formData = new FormData(form)
            if (mode === "upload" && file) formData.set("file", file)
            if (mode === "upload" && editing) formData.set("repo_id", editing.id)
            if (mode === "github") formData.set("url", editing?.url ?? input.value.trim())
            void action.run(async () => {
              const connected = await api<Repo>(mode === "github" ? "/repositories/github" : "/repositories/upload",
                mode === "github" ? payload(Object.fromEntries(formData)) : { method: "POST", body: formData })
              select(connected)
              onChange()
              form.reset()
              setFile(null)
              setEditing(null)
              notify(connected.job?.status === "complete" ? "Snapshot ready" : "Analysis queued")
            })
          }}>
            {mode === "github" ? <>
              <label>GitHub repository URL<input type="url" name="url" defaultValue={editing?.url ?? ""} readOnly={Boolean(editing)} required
                placeholder="https://github.com/owner/repository" aria-invalid={Boolean(fieldError) || undefined}
                aria-describedby={fieldError ? "repo-field-error" : undefined} onChange={() => setFieldError("")}/></label>
              <div className="split">
                <label>Branch, tag or commit<input name="ref" list="github-branches" placeholder="Default branch" maxLength={250}/>
                  {branches.data && <datalist id="github-branches">{branches.data.map(branch => <option key={branch} value={branch}/>)}</datalist>}</label>
                <label>Private repository token<input type="password" name="token" autoComplete="off" required={Boolean(editing?.private)} placeholder="Optional for public repositories"/>
                  <small>Use repository-scoped read access. The token is used for this request.</small></label>
              </div>
              {branches.error && <small className="muted">Branch lookup unavailable. Enter a reference manually.</small>}
            </> : <label className="drop-zone" onDragOver={event => event.preventDefault()} onDrop={event => {
              event.preventDefault()
              if (!action.busy) chooseFile(event.dataTransfer.files[0] ?? null)
            }}><Upload size={25}/><b>{file?.name || "Drop a Python project ZIP here"}</b><span id="zip-hint">{file ? "Ready to upload" : "Choose a file up to 25 MB."}</span>
              <input type="file" name="file" aria-label="Python project ZIP" accept=".zip" disabled={action.busy}
                aria-invalid={Boolean(fieldError) || undefined} aria-describedby={fieldError ? "repo-field-error" : "zip-hint"}
                onChange={event => { if (!chooseFile(event.target.files?.[0] ?? null)) event.target.value = "" }} required={!file}/></label>}
            {fieldError && <FieldError id="repo-field-error">{fieldError}</FieldError>}
            {action.error && <ErrorBox message={action.error}/>}
            <Button variant="primary" disabled={action.busy}>{action.busy ? "Preparing source files…" : "Start analysis"} <ArrowRight size={16}/></Button>
          </form>
          {action.busy && <Loading label={mode === "upload" ? "Uploading and validating archive" : "Fetching the selected revision"}/>}
        </div>
      </Panel></div>}
    <Panel title="Connected repositories" caption={repos.length + " repositories"}>
      {retry.error && <ErrorBox message={retry.error}/>}
      {repos.length ? <div className="record-list">{repos.map(repo => <div className="repo-item" key={repo.id}>
        <div className="record"><div className="feature-icon purple"><FolderGit2 size={19}/></div>
          <div className="record-main"><h3>{repo.name}</h3><small>{repo.origin === "upload" ? "ZIP archive" : repo.origin === "demo" ? "Demo fixture" : "GitHub"} · {repo.snapshots.length} snapshots</small></div>
          <Flag tone={repo.job?.status === "failed" ? "red" : repo.job?.status === "complete" ? "green" : repo.job ? "orange" : ""}>{repo.job?.status ?? "connected"}</Flag></div>
        {repo.job && <div className="job-progress"><span>{repo.job.stage}</span><progress max={100} value={repo.job.progress} aria-label="Analysis progress"/></div>}
        <div className="row wrap repo-actions">
          {repo.snapshots.length > 0 && <Button onClick={() => { select(repo); go("/app/architecture") }}><Network size={15}/> Open latest snapshot</Button>}
          {!demo && <Button disabled={action.busy} onClick={() => scan(repo)}>Rescan</Button>}
          {!demo && <Button onClick={() => setRemove(repo)} variant="danger">Delete</Button>}
          {repo.job && ["interrupted", "failed"].includes(repo.job.status) && <Button onClick={() => void retry.run(async () => {
            await api("/jobs/" + repo.job?.id, payload({}))
            onChange()
          })} disabled={retry.busy}>Retry scan</Button>}
        </div>
      </div>)}</div> : <Empty title="No repositories connected">Your imported revisions will appear here.</Empty>}
    </Panel>
    {remove && <Dialog title="Delete repository?" onClose={() => setRemove(null)}><div className="form">
      <p>This permanently deletes {remove.name}, its snapshots, and linked analyses and reports.</p>
      {removal.error && <ErrorBox message={removal.error}/>}
      <div className="row"><Button type="button" onClick={() => setRemove(null)}>Cancel</Button><Button variant="danger" disabled={removal.busy}
        onClick={() => void removal.run(async () => {
          await api("/repositories/" + remove.id, { method: "DELETE" })
          setRemove(null)
          onChange()
          notify("Repository deleted")
        })}>Delete repository</Button></div>
    </div></Dialog>}
  </div>
}
