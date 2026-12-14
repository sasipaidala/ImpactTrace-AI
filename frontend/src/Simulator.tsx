import { lazy, Suspense, useEffect, useState } from "react"
import { GitBranch, Play } from "lucide-react"
import type { editor } from "monaco-editor"
import { Orbit } from "./Orbit"
import { api, payload } from "./api"
import { DiffView, ImpactResult } from "./ImpactResult"
import { useAction, useRemote } from "./hooks"
import { clearReviewDraft, readReviewDraft } from "./reviewDraft"
import type { Graph, Impact, Snapshot, Source } from "./types"
import { Button, ErrorBox, Heading, Loading, Panel } from "./ui"

const SimulationDiff = lazy(() => import("./MonacoDiff").then(module => ({ default: module.SimulationDiff })))
const SOURCE_BYTE_LIMIT = 256 * 1024
const encoder = new TextEncoder()

function SimulationEditor({ source, snapshot, graph, demo, notify, initialDraft }: {
  source: Source; snapshot: Snapshot; graph: Graph; demo: boolean; notify: (value: string) => void; initialDraft?: string
}) {
  const [comparison, setComparison] = useState<editor.IStandaloneDiffEditor | null>(null)
  const [changed, setChanged] = useState(false)
  const [tooLarge, setTooLarge] = useState(false)
  const [result, setResult] = useState<Impact | null>(null)
  const [diff, setDiff] = useState(false)
  const action = useAction()
  const copy = useAction()
  const proposed = comparison?.getModifiedEditor()
  const original = comparison?.getModel()?.original

  useEffect(() => {
    const models = comparison?.getModel()
    if (!models) return

    const base = models.original.getValue(undefined, true)
    const sync = () => {
      const draft = models.modified.getValue(undefined, true)
      setChanged(draft !== base)
      setTooLarge(encoder.encode(draft).length > SOURCE_BYTE_LIMIT)
      setResult(null)
      setDiff(false)
    }
    sync()
    const subscription = models.modified.onDidChangeContent(sync)
    return () => subscription.dispose()
  }, [comparison])

  function replaceDraft(text: string | undefined) {
    const model = proposed?.getModel()
    if (!proposed || !model || text === undefined) return

    proposed.pushUndoStop()
    proposed.executeEdits("draft", [{ range: model.getFullModelRange(), text }])
    proposed.pushUndoStop()
  }

  return <div className="page-stack">
    <Panel title="Edit proposed source" caption="The repository revision remains immutable" action={<div className="row wrap">
      {demo && source.path === "store/pricing.py" && <Button disabled={!proposed || action.busy}
        onClick={() => replaceDraft(original?.getValue().replace("subtotal // int(discount)", "round(subtotal * (1 - discount))"))}>Try sample fix</Button>}
      <Button disabled={!changed || action.busy} onClick={() => replaceDraft(original?.getValue())}>Reset edit</Button>
      <Button variant="primary" disabled={!changed || tooLarge || action.busy} onClick={() => void action.run(async () => {
        const model = proposed?.getModel()
        if (!model) return
        setResult(await api<Impact>("/simulations/" + snapshot.id,
          payload({ path: source.path, proposed: model.getValue(undefined, true) })))
      })}>{action.busy ? <Orbit/> : <Play size={16}/>}{action.busy ? "Analyzing…" : "Analyze proposed change"}</Button>
    </div>}>
      {action.error && <ErrorBox message={action.error}/>}
      {copy.error && <ErrorBox message={copy.error}/>}
      {tooLarge && <ErrorBox message="Proposed source exceeds the 256 KiB limit."/>}
      <div className="code-toolbar row between wrap">
        <span className="row muted"><GitBranch size={15}/> Original · <code>{snapshot.revision.slice(0, 8)}</code></span>
        <div className="row wrap">
          <Button className="small" disabled={!proposed || action.busy}
            onClick={() => proposed?.trigger("toolbar", "undo", null)}>Undo</Button>
          <Button className="small" disabled={!proposed || action.busy}
            onClick={() => proposed?.trigger("toolbar", "redo", null)}>Redo</Button>
          <Button className="small" disabled={!proposed || copy.busy} onClick={() => void copy.run(async () => {
            const model = proposed?.getModel()
            if (!model) return
            await navigator.clipboard.writeText(model.getValue(undefined, true))
            notify("Proposed code copied")
          })}>Copy proposed code</Button>
        </div>
      </div>
      <Suspense fallback={<Loading label="Loading diff editor"/>}>
        <SimulationDiff path={source.path} original={source.source} proposed={initialDraft} readOnly={action.busy} onMount={setComparison}/>
      </Suspense>
      <div className="graph-caption row between wrap"><span>Proposed source · Ctrl+M toggles Tab focus</span>
        {result?.result.diff && <Button onClick={() => setDiff(!diff)} aria-pressed={diff}>{diff ? "Hide" : "Show"} unified diff</Button>}</div>
      {diff && result?.result.diff && <DiffView diff={result.result.diff}/>}
    </Panel>
    {result && <ImpactResult impact={result} graph={graph}/>}
  </div>
}

export function Simulator({ snapshot, graph, query, demo, notify }: {
  snapshot: Snapshot; graph: Graph; query: URLSearchParams; demo: boolean; notify: (value: string) => void;
}) {
  const files = useRemote<string[]>("/sources/" + snapshot.id)
  const [choice, setChoice] = useState(query.get("path") || "")
  const path = choice || (demo && files.data?.includes("store/pricing.py") ? "store/pricing.py" : files.data?.[0]) || ""
  const proposal = query.get("proposal")
  const [draft] = useState(() => ({ path, source: readReviewDraft(proposal, snapshot.id, path) }))
  useEffect(() => clearReviewDraft(proposal), [proposal])
  const source = useRemote<Source>(path ? "/sources/" + snapshot.id + "?path=" + encodeURIComponent(path) : null)
  return <div className="page-stack"><Heading title="What-if simulator">Edit a working copy and review the static impact before changing the repository.</Heading>
    {files.error && <ErrorBox message={files.error} retry={files.refresh}/>}
    {files.loading && <Loading/>}
    {files.data && <Panel><div className="panel-body"><label className="row wrap">Source file <select aria-label="Source file" value={path} onChange={event => setChoice(event.target.value)}>
      {files.data.map(file => <option key={file}>{file}</option>)}</select></label></div></Panel>}
    {source.error && <ErrorBox message={source.error} retry={source.refresh}/>}
    {source.loading && <Loading label="Loading original source"/>}
    {source.data && <SimulationEditor key={source.data.path} initialDraft={source.data.path === draft.path ? draft.source : undefined} source={source.data} snapshot={snapshot} graph={graph} demo={demo} notify={notify}/>}
  </div>
}
