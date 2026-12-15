import { useState } from "react"
import { Orbit } from "./Orbit"
import { SplitConfirm } from "./SplitConfirm"
import { FileWell, UploadButton, useTransfer } from "./Transfers"
import { LiquidTabs } from "./LiquidTabs"
import { ArrowRight, FolderGit2, Network, FileArchive, GitBranch } from "lucide-react"
import { api, payload } from "./api"
import { go, useAction, useRemote } from "./hooks"
import type { Repo } from "./types"
import { Button, Empty, ErrorBox, FieldError, Flag, Heading, Hint, NavLink, Panel } from "./ui"

export function Repositories({ repos, demo, onChange, select, notify }: {
  repos: Repo[]; demo: boolean; onChange: () => void; select: (repo: Repo) => void; notify: (message: string) => void;
}) {
  const [mode, setMode] = useState("github")
  const [file, setFile] = useState<File | null>(null)
  const [fieldError, setFieldError] = useState("")
  const [editing, setEditing] = useState<Repo | null>(null)
  const [remove, setRemove] = useState<Repo | null>(null)
  const action = useTransfer()
  const retry = useAction()
  const branches = useRemote<string[]>(editing?.origin === "github" && !editing.private ? "/repositories/" + editing.id + "/branches" : null)
  function chooseFile(candidate: File | null) {
    action.reset()
    let error = ""
    if (candidate) {
      if (!candidate.name.toLowerCase().endsWith(".zip")) error = "Choose a .zip archive."
      else if (!candidate.size) error = "Choose a ZIP archive that contains files."
      else if (candidate.size > 25 * 1024 * 1024) error = "Choose a ZIP archive up to 25 MB."
    }
    setFile(error ? null : candidate)
    setFieldError(error)
  }
  function scan(repo: Repo) {
    action.reset()
    setEditing(repo)
    setMode(repo.origin)
    setFile(null)
    setFieldError("")
    document.getElementById("connect-repo")?.focus()
  }

  return <div className="page-stack">
    <Heading title="Repositories">Connect Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++ projects and keep track of their analyzed revisions.</Heading>
    {demo ? <Hint>Demo data stays in this session. {import.meta.env.VITE_REGISTRATION_MODE === "disabled"
      ? "Repository imports require an authorized developer account."
      : <><NavLink className="text-link" to="/register">Create an account</NavLink> to import a repository.</>}</Hint> :
      <div id="connect-repo" tabIndex={-1}><Panel title={editing ? "Scan another revision" : "Connect a repository"}
        caption={editing?.name ?? "Choose how to import your source."}
        action={editing && <Button disabled={action.busy} onClick={() => { setEditing(null); chooseFile(null) }}>Cancel rescan</Button>}>
        <div className="panel-body">
          <LiquidTabs label="Repository source" value={mode} disabled={Boolean(editing) || action.busy}
            onChange={next => { setMode(next); setFieldError(""); action.reset() }} options={[
              { value: "github", label: "GitHub", icon: <GitBranch size={16}/> },
              { value: "upload", label: "ZIP upload", icon: <FileArchive size={16}/> },
            ]}/>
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
            void action.runTransfer(async progress => {
              const connected = await api<Repo>(mode === "github" ? "/repositories/github" : "/repositories/upload",
                mode === "github" ? payload({ ...Object.fromEntries(formData), interpret_workflows: formData.has("interpret_workflows") }) : { method: "POST", body: formData, onUpload: progress })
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
              {!editing?.private && <label className="row checkbox"><input type="checkbox" name="interpret_workflows"/>
                Let Gemini interpret anonymous workflow counts after this public repository scan when Gemini is enabled.</label>}
              {branches.error && <small className="muted">Branch lookup unavailable. Enter a reference manually.</small>}
            </> : <FileWell label="Source project ZIP" title="Drop a source project ZIP here" hint="ZIP · up to 25 MB"
              file={file} accept=".zip" disabled={action.busy} errorId={fieldError ? "repo-field-error" : undefined} onFile={chooseFile}/>}
            {fieldError && <FieldError id="repo-field-error">{fieldError}</FieldError>}
            {action.error && <ErrorBox message={action.error}/>}
            {mode === "upload" ? <UploadButton transfer={action} label="Start analysis"
              processing="Archive sent · awaiting validation" success="Archive accepted"/> :
              <Button variant="primary" disabled={action.busy}>{action.busy ? <><Orbit/>Fetching the selected revision…</> : <>Start analysis <ArrowRight size={16}/></>}</Button>}
          </form>
        </div>
      </Panel></div>}
    <Panel title="Connected repositories" caption={repos.length + " repositories"}>
      {retry.error && <ErrorBox message={retry.error}/>}
      {repos.length ? <div className="record-list">{repos.map(repo => <div className="repo-item" key={repo.id}>
        <div className="record"><div className="feature-icon purple"><FolderGit2 size={19}/></div>
          <div className="record-main"><h3>{repo.name}</h3><small>{repo.origin === "upload" ? "ZIP archive" : repo.origin === "demo" ? "Demo fixture" : "GitHub"} · {repo.snapshots.length} snapshots</small></div>
          <Flag tone={repo.job?.status === "failed" ? "red" : repo.job?.status === "complete" ? "green" : repo.job ? "orange" : ""}>{repo.job?.status ?? "connected"}</Flag></div>
        {repo.job && <div className="job-progress">
          <span className="scan-stack" aria-hidden="true">{[0,15,70,100].map(n=><i key={n} data-done={repo.job!.progress>=n}/>)}</span><span className="row" role="status">
          {["queued", "running"].includes(repo.job.status) && <Orbit percent={repo.job.progress}/>}
          {repo.job.stage} · {repo.job.progress}%</span><progress max={100} value={repo.job.progress} aria-label="Analysis progress"/></div>}
        <div className="row wrap repo-actions">
          {repo.snapshots.length > 0 && <Button onClick={() => { select(repo); go("/app/architecture") }}><Network size={15}/> Open latest snapshot</Button>}
          {repo.snapshots.length > 0 && <Button onClick={() => {
            select(repo); go("/app/workflows?snapshot=" + encodeURIComponent(repo.snapshots[0].id))
          }}><GitBranch size={15}/> Open workflows</Button>}
          {!demo && <Button disabled={action.busy} onClick={() => scan(repo)}>Rescan</Button>}
          {!demo && <Button onClick={() => setRemove(repo)} variant="danger">Delete</Button>}
          {repo.job && ["interrupted", "failed"].includes(repo.job.status) && <Button onClick={() => void retry.run(async () => {
            await api("/jobs/" + repo.job?.id, payload({}))
            onChange()
          })} disabled={retry.busy}>Retry scan</Button>}
        </div>
      </div>)}</div> : <Empty title="No repositories connected">Your imported revisions will appear here.</Empty>}
    </Panel>
    {remove && <SplitConfirm subject="repository" onClose={() => setRemove(null)}
      detail={"This permanently deletes " + remove.name + ", its snapshots, and linked analyses and reports."}
      onConfirm={async () => {
        await api("/repositories/" + remove.id, { method: "DELETE" })
        if (editing?.id === remove.id) { setEditing(null); chooseFile(null) }
        onChange()
        notify("Repository deleted")
      }}/>}
  </div>
}
