import { useState } from "react"
import { ContextExplanation } from "./ContextExplanation"
import { SemanticPanel, type Semantic } from "./SemanticPanel"
import { api, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import { GeminiAccessHint, type AiAccess } from "./GeminiAccess"
import { LiquidTabs } from "./LiquidTabs"
import type { Repo, Snapshot } from "./types"
import { Button, ErrorBox, Heading, Hint, Loading, Panel, utc } from "./ui"

type Package = {
  manifest: string; conditional?: boolean
  ecosystem: string; name: string; declared: string | null; resolved: string | null; pinned: string | null
}
type Verification = Package & {
  registry: { latest?: string; source?: string; verified_at?: string; runtime_constraint?: string; deprecated?: boolean }
  update?: string
  advisory: { status: string; verified_at?: string; observations?: {
    id: string; source: string; fixed: string[]; severity: string[]; ranges: Record<string, string>[] }[] }
}
type Remote = {
  remote_revision: string; relation: string; verified_at: string; source: string; reanalysis_recommended: boolean
  stages: Record<string, string>
  commits?: { sha: string; message: string }[]
  pull_requests?: { number: number; title: string }[]
  tags?: { name: string }[]
  releases?: { tag_name: string }[]
  ci?: { state: string; total_count: number }
  check_runs?: { name: string; status: string; conclusion: string | null }[]
  changes?: { files: string[] }
}
type Health = {
  static: { components: number; relationships: number; cycles: number; parser_issues: number;
    coverage?: { eligible: number; analyzed: number; languages: Record<string, number> };
    recommendations: { priority: string; category: string; evidence: string; action: string }[] }
  remote: Remote | null; packages: Package[]; verified_packages: Verification[]; semantic: Semantic[]
  ai_access?: AiAccess; review_components: string[]; semantic_topics?: string[]
  github_available: boolean; registry_available: boolean; manifest_inventory_available: boolean; semantic_available: boolean
}
const packageId = (row: Package) => JSON.stringify([row.ecosystem, row.name, row.manifest])
const topics = ["architecture", "code quality", "performance", "testing", "documentation", "maintainability",
  "security review", "dependency updates", "change impact", "incident hypotheses"]

export function RepositoryHealth({ snapshot, repo, refreshRepositories }: {
  snapshot: Snapshot; repo: Repo; refreshRepositories: () => void
}) {
  const endpoint = "/repository-health/" + snapshot.id
  const health = useRemote<Health>(endpoint)
  const action = useAction()
  const [view, setView] = useState<"combined" | "static" | "gemini">("combined")
  const [topic, setTopic] = useState(topics[0])
  const [component, setComponent] = useState("")
  const [semantic, setSemantic] = useState<Semantic | null>(null)
  const [packageKey, setPackageKey] = useState("")
  const [notice, setNotice] = useState("")
  const info = health.data
  const selection = info?.packages.find(row => packageId(row) === packageKey)
  async function request(body: Record<string, unknown>) {
    await action.run(async () => {
      setNotice("")
      const result = await api<Semantic>(endpoint, payload({ ...body, external: true }))
      if (body.stage === "semantic") setSemantic(result)
      health.refresh()
    })
  }
  return <div className="page-stack">
    <Heading title="Repository Health">{repo.name} · {snapshot.branch} · {snapshot.revision}</Heading>
    <ContextExplanation snapshot={snapshot.id} context={{ area: "health" }} title="Explain health"/>
    {health.error && <ErrorBox message={health.error}/>}
    {health.loading && <Loading/>}
    {action.error && <ErrorBox message={action.error}/>}
    {notice && <Hint>{notice}</Hint>}
    {info && <>
      <LiquidTabs label="Intelligence view" value={view} onChange={setView} options={[
        {value: "combined", label: "Combined Intelligence"}, {value: "static", label: "Static Intelligence"},
        {value: "gemini", label: "Gemini Intelligence"},
      ]}/>
      {view !== "gemini" && <Panel title="Static findings"><div className="panel-body form">
        <p>{info.static.components} components · {info.static.relationships} relationships · {info.static.cycles} cyclic clusters
          · {info.static.parser_issues} parser issues</p>
        {info.static.coverage && <p>Language coverage · {info.static.coverage.analyzed} / {info.static.coverage.eligible} files · {Object.entries(info.static.coverage.languages).map(([name, count]) => `${name} ${count}`).join(" · ")}</p>}
        <p>Test coverage unavailable.</p>
        {info.static.recommendations.map(row => <div className="inline-finding" key={row.category + row.evidence}>
          <strong>{row.category} · {row.priority}</strong><p>{row.evidence} {row.action}</p>
        </div>)}
      </div></Panel>}
      {view === "combined" && <>
        <Panel title="Live GitHub status"><form className="panel-body form" onSubmit={event => {
          event.preventDefault()
          const form = event.currentTarget
          const token = String(new FormData(form).get("token") || "")
          form.reset()
          void request({stage: "github", token})
        }}>
          {info.remote && <div className="page-stack">
            <p>Remote revision <code>{info.remote.remote_revision}</code> · {info.remote.relation}</p>
            <p>Verified {utc(info.remote.verified_at)} via <a href={info.remote.source} target="_blank" rel="noreferrer">GitHub</a>.</p>
            <p>{Object.entries(info.remote.stages).map(([name, state]) => name.replaceAll("_", " ") + " " + state).join(" · ")}</p>
            {info.remote.ci && <p>Combined commit status {info.remote.ci.state} · {info.remote.ci.total_count} reported statuses</p>}
            {info.remote.check_runs?.map((row, index) => <p key={index}>Check · {row.name} · {row.conclusion || row.status}</p>)}
            {info.remote.commits?.map(row => <p key={row.sha}>{row.sha.slice(0, 8)} · {row.message}</p>)}
            {info.remote.changes?.files.length ? <p>Changed paths include {info.remote.changes.files.join(", ")}.</p> : null}
            {info.remote.releases?.length ? <p>Releases {info.remote.releases.map(row => row.tag_name).join(", ")}</p> : null}
            {info.remote.tags?.length ? <p>Tags {info.remote.tags.map(row => row.name).join(", ")}</p> : null}
            {info.remote.pull_requests?.map(row => <p key={row.number}>PR #{row.number} · {row.title}</p>)}
          </div>}
          {info.github_available ? <>
            {(repo.private || info.remote?.reanalysis_recommended) && <label>Repository-scoped read token
              <input name="token" type="password" autoComplete="off" maxLength={500}/></label>}
            <div className="row wrap"><Button disabled={action.busy}>Verify GitHub revision</Button>
              {info.remote?.reanalysis_recommended && <Button type="button" disabled={action.busy} onClick={event => {
                const token = String(new FormData(event.currentTarget.form ?? undefined).get("token") || "")
                event.currentTarget.form?.reset()
                void action.run(async () => {
                  await api("/repositories/github", payload({url: repo.url, ref: snapshot.branch, token}))
                  refreshRepositories()
                  setNotice("Analysis requested. Open the new snapshot from Repositories when the scan completes.")
                })
              }}>Analyze current remote ref</Button>}</div>
          </> : <Hint>GitHub verification is available for connected developer repositories.</Hint>}
        </form></Panel>
        <Panel title="Dependencies and advisories"><div className="panel-body form">
          <p>{info.manifest_inventory_available ? `${info.packages.length} recorded direct dependencies.` :
            "Manifest inventory is unavailable on this snapshot."}</p>
          {!info.registry_available && <Hint>External registry requests require an authorized public GitHub repository.</Hint>}
          {info.packages.length > 0 && <label>Dependency
            <select value={packageKey} onChange={event => setPackageKey(event.target.value)}>
              <option value="">Select package</option>{info.packages.map(row =>
                <option value={packageId(row)} key={packageId(row)}>{row.ecosystem}/{row.name} · {row.manifest}{row.conditional ? " (conditional)" : ""}</option>)}
            </select></label>}
          {selection && <p>Declared {selection.declared ?? "unknown"} · Resolved {selection.resolved ?? "unknown"}
            · Declared pin {selection.pinned ?? "none"}</p>}
          {selection && !["npm", "PyPI", "Maven"].includes(selection.ecosystem) && <Hint>Local manifest evidence only.</Hint>}
          {selection && info.registry_available && ["npm", "PyPI", "Maven"].includes(selection.ecosystem) && <Button disabled={action.busy} onClick={() => {
            void request({stage: "package", name: selection.name, ecosystem: selection.ecosystem, manifest: selection.manifest})
          }}>Check public registry and OSV</Button>}
          {info.verified_packages.map(row => <div className="inline-finding" key={packageId(row)}>
            <strong>{row.name} · {row.ecosystem} · {row.manifest}</strong>
            <p>Registry version {row.registry.latest ?? "unavailable"} · Update {row.update ?? "unknown"}
              {row.registry.deprecated && " · Deprecated"}</p>
            {row.registry.runtime_constraint && <p>Runtime constraint {row.registry.runtime_constraint}</p>}
            {row.registry.source && <a href={row.registry.source} target="_blank" rel="noreferrer">Registry evidence · {utc(row.registry.verified_at!)}</a>}
            <p>OSV {row.advisory.status}{row.advisory.verified_at && " · " + utc(row.advisory.verified_at)}.
              {row.advisory.status === "verified" && ` ${row.advisory.observations?.length ?? 0} matches for the checked version.`}</p>
            {row.advisory.observations?.map(item => <p key={item.id}>
              <a href={item.source} target="_blank" rel="noreferrer">{item.id}</a>
              {" · Checked "}{row.resolved ?? row.pinned}{" · Fixed "}{item.fixed.join(", ") || "unknown"}
              {item.severity.length > 0 && " · " + item.severity.join(", ")}
              {item.ranges.length > 0 && " · " + item.ranges.map(entry =>
                Object.entries(entry).map(([kind, version]) => kind + " " + version).join(", ")).join(" / ")}
            </p>)}
          </div>)}
        </div></Panel>
      </>}
      {view !== "static" && <>
        <Panel title="Gemini Intelligence"><div className="panel-body form">
          {info.semantic_available ? <>
            <label>Analysis topic<select value={topic} onChange={event => setTopic(event.target.value)}>
              {(info.semantic_topics ?? topics).map(item => <option key={item}>{item}</option>)}</select></label>
            <label>Focus component<select value={component} onChange={event => setComponent(event.target.value)}>
              <option value="">Repository overview</option>
              {info.review_components.map(item => <option key={item}>{item}</option>)}
            </select></label>
            <Hint>Generation sends anonymous typed facts. Source code, question text, paths and logs stay local.</Hint>
            <Button disabled={action.busy} onClick={() => void request({stage: "semantic", topic, component})}>{action.busy ? "Analyzing…" : "Analyze with Gemini"}</Button>
          </> : <GeminiAccessHint access={info.ai_access}/>}
        </div></Panel>
        {semantic && semantic.status !== "complete" && <SemanticPanel result={semantic} snapshot={snapshot.id}/>}
        {info.semantic.map((result, index) => <SemanticPanel key={index} result={result} snapshot={snapshot.id}/>)}
      </>}
    </>}
  </div>
}
