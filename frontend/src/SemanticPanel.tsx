import { CodeLink, Panel, utc } from "./ui"

export type Semantic = {
  status: string; notice?: string; cached?: boolean; observations?: {
    status: string; category: string; priority: string; finding: string; recommendation: string;
    validation: string; evidence_ids: string[] }[]
  topic?: string; requested_model?: string; serving_model?: string; verified_at?: string
  evidence?: Record<string, { label: string; path?: string; line?: number; verified_at?: string; source?: string }>
}

export function SemanticPanel({ result, snapshot }: { result: Semantic; snapshot?: string }) {
  if (result.status !== "complete") return <p role="status">{result.notice || "Semantic generation is incomplete."}</p>
  return <Panel title="Gemini observations" caption={result.topic}>
    <div className="panel-body page-stack">
      <small>{result.cached && "Cached interpretation · "}Requested {result.requested_model}. Serving model {result.serving_model ?? "unreported"}.
        Retrieved {result.verified_at && utc(result.verified_at)}.</small>
      {result.observations?.map((item, index) => <div className="inline-finding" key={index}>
        <strong>{item.category} · {item.priority} · {item.status}</strong>
        <p>{item.finding}</p><p>{item.recommendation}</p><p>Verification step · {item.validation}</p>
        {item.evidence_ids.map(id => {
          const ref = result.evidence?.[id]
          return ref && <div key={id}>{ref.path ? <CodeLink path={ref.path} line={ref.line} snapshot={snapshot}/> : ref.label}
            {ref.source && <a href={ref.source} target="_blank" rel="noreferrer"> Provider evidence</a>}
            {ref.verified_at && <small> · {utc(ref.verified_at)}</small>}</div>
        })}
      </div>)}
    </div>
  </Panel>
}
