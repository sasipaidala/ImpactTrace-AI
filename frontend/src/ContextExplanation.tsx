import { useEffect, useRef, useState } from "react"
import { api, payload } from "./api"
import { GeminiAccessHint, type AiAccess } from "./GeminiAccess"
import { describe, useRemote } from "./hooks"
import { SemanticPanel, type Semantic } from "./SemanticPanel"
import { Button, Disclosure, ErrorBox, Loading } from "./ui"

export type ExplanationContext =
  | { area: "architecture" | "dependencies"; component?: string; peer?: string }
  | { area: "code"; component: string }
  | { area: "code"; path: string; line: number; end: number }
  | { area: "impact" | "simulation" | "incident" | "pull-request"; id: string }
  | { area: "workflow"; id: string; component?: string }
  | { area: "health" }

const codeTopics = [
  ["code explanation", "Explain code"],
  ["execution logic", "Explain execution logic"],
  ["code quality", "Review code quality"],
  ["refactoring", "Suggest improvements"],
  ["beginner explanation", "Explain for beginners"],
  ["component relationships", "Explain component relationships"],
]

function RequestExplanation({ snapshot, context, title }: { snapshot: string; context: ExplanationContext; title: string }) {
  const access = useRemote<AiAccess>("/ai-access")
  const [topic, setTopic] = useState(codeTopics[0][0])
  const [result, setResult] = useState<Semantic>()
  const [error, setError] = useState("")
  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function generate(regenerate = false) {
    if (pending.current) return
    const controller = new AbortController()
    pending.current = controller
    setError("")
    setCopied(false)
    setBusy(true)
    try {
      const focus = context.area === "code" ? { ...context, topic } : context
      const reply = await api<Semantic>("/repository-health/" + snapshot, {
        ...payload({ stage: "semantic", context: focus, external: true, regenerate }), signal: controller.signal,
      })
      if (!controller.signal.aborted) setResult(reply)
    } catch (reason) {
      if (!controller.signal.aborted) setError(describe(reason))
    } finally {
      if (pending.current === controller) {
        pending.current = null
        setBusy(false)
      }
    }
  }
  return <div className="panel-body form" aria-busy={busy}>
    <p className="muted">Only anonymous analysis facts from eligible public snapshots are shared. Source, proposed code, and logs stay local.</p>
    {access.loading && <Loading label="Checking Gemini access"/>}
    {access.error && <ErrorBox message={access.error} retry={access.refresh}/>}
    {access.data && access.data.status !== "ready" && <GeminiAccessHint access={access.data}/>}
    {context.area === "code" && <label>Explanation focus<select value={topic} disabled={busy} onChange={event => {
      setTopic(event.target.value); setResult(undefined); setError(""); setCopied(false)
    }}>{codeTopics.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}
    <div className="row wrap">
      <Button type="button" disabled={access.data?.status !== "ready" || busy}
        onClick={() => void generate(result?.status === "complete")}>
        {busy ? "Requesting Gemini…" : result?.status === "complete" ? "Regenerate with Gemini" : title + " with Gemini"}
      </Button>
      {busy && <Button type="button" onClick={() => {
        pending.current?.abort(); pending.current = null; setBusy(false)
      }}>Stop waiting</Button>}
      {result?.status === "complete" && <Button type="button" disabled={busy} onClick={() => {
        const text = (result.observations ?? []).map(item =>
          [item.finding, item.recommendation, item.validation, item.evidence_ids.map(id => {
            const ref = result.evidence?.[id]
            return ref?.path ? ref.path + (ref.line ? ":" + ref.line : "") : ref?.label ?? id
          }).join(", ")].join("\n")).join("\n\n")
        void navigator.clipboard.writeText("Gemini interpretation · " + (result.serving_model ?? "Serving model unreported") +
          "\n\n" + text).then(() => setCopied(true), reason => setError(describe(reason)))
      }}>Copy interpretation</Button>}
    </div>
    {copied && <small role="status">Interpretation copied</small>}
    {error && <ErrorBox message={error}/>}
    {result && <SemanticPanel result={result} snapshot={snapshot}/>}
  </div>
}

export function ContextExplanation({ snapshot, context, title }: { snapshot: string; context: ExplanationContext; title: string }) {
  return <Disclosure title={title} className="compact-details" defer>
    <RequestExplanation key={JSON.stringify([snapshot, context])} snapshot={snapshot} context={context} title={title}/>
  </Disclosure>
}
