import { lazy, Suspense, useState } from "react"
import { api, payload } from "./api"
import { GeminiAccessHint, type AiAccess } from "./GeminiAccess"
import { go, useAction, useRemote } from "./hooks"
import { storeReviewDraft } from "./reviewDraft"
import { Button, ErrorBox, Hint, Loading, Panel } from "./ui"
import type { Node, Source } from "./types"

const Comparison = lazy(() => import("./MonacoDiff").then(module => ({ default: module.SimulationDiff })))
const GOALS = ["code explanation", "potential bugs", "code quality", "performance", "security review", "refactoring", "regression tests"]

type Review = {
  status: string
  notice?: string
  requested_model?: string
  serving_model?: string
  proposed_source?: string | null
  evidence?: { path: string; line: number; end: number }
  review?: {
    status: string; explanation: string; recommendation: string; expected_benefit: string
    side_effects: string; verification: string[]
  }
}

export function ComponentReview({ snapshot, source, component }: { snapshot: string; source: Source; component: Node }) {
  const action = useAction()
  const ai = useRemote<AiAccess>("/ai-access")
  const [topic, setTopic] = useState(GOALS[0])
  const [consent, setConsent] = useState(false)
  const [result, setResult] = useState<Review>()
  const notes = result?.review
  return <Panel title="Gemini component review" caption={component.label}>
    <div className="panel-body form">
      {ai.data?.status !== "ready" && <GeminiAccessHint access={ai.data ?? undefined}/>}
      <label>Review goal<select value={topic} onChange={event => setTopic(event.target.value)}>
        {GOALS.map(goal => <option key={goal}>{goal}</option>)}
      </select></label>
      <label className="row"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)}/>
        Send the selected component to Gemini if its source is approved for external review.</label>
      <Hint>The server blocks confidential and unapproved source. Suggestions stay separate from the repository.</Hint>
      <Button disabled={!consent || action.busy || ai.data?.status !== "ready"} onClick={() => void action.run(async () => {
        setResult(undefined)
        setResult(await api<Review>("/repository-health/" + snapshot, payload({
          stage: "review", external: true, topic, component: component.id,
        })))
      })}>{action.busy ? "Reviewing component" : "Review component"}</Button>
      {action.error && <ErrorBox message={action.error}/>}
      {result?.notice && <Hint>{result.notice}</Hint>}
      {notes && <>
        <small>Gemini {notes.status} · {result.serving_model ?? "Serving model unreported"}</small>
        <p>{notes.explanation}</p>
        <p><strong>Recommendation</strong> {notes.recommendation}</p>
        <p><strong>Expected benefit</strong> {notes.expected_benefit}</p>
        <p><strong>Potential side effects</strong> {notes.side_effects}</p>
        {result.evidence && <p>Source evidence · {result.evidence.path}, lines {result.evidence.line}–{result.evidence.end}</p>}
        <ul>{notes.verification.map((step, index) => <li key={index}>{step}</li>)}</ul>
      </>}
    </div>
    {typeof result?.proposed_source === "string" && <>
      <Suspense fallback={<Loading label="Loading proposal comparison"/>}>
        <Comparison path={source.path} original={source.source} proposed={result.proposed_source} readOnly/>
      </Suspense>
      <div className="panel-body">
        <Button onClick={() => {
          if (typeof result.proposed_source === "string") go(storeReviewDraft(snapshot, source.path, result.proposed_source))
        }}>Open proposal in What-if</Button>
      </div>
    </>}
  </Panel>
}
