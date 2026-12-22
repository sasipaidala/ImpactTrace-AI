import { lazy, Suspense, useEffect, useState } from "react"
import { ArrowRight, Braces, Copy, FileCode2, Search } from "lucide-react"
import { ContextExplanation } from "./ContextExplanation"
import { useAction, useRemote } from "./hooks"
import type { Graph, Source } from "./types"
import { Button, ErrorBox, Heading, Loading, NavLink, Panel } from "./ui"

const loadSourceEditor = () => import("./MonacoEditors").then(module => ({ default: module.SourceEditor }))
const SourceEditor = lazy(loadSourceEditor)
const ComponentReview = lazy(() => import("./ComponentReview").then(module => ({ default: module.ComponentReview })))

export function Files({ graph, query, notify, demo }: { graph: Graph; query: URLSearchParams; notify: (value: string) => void; demo: boolean }) {
  const files = useRemote<string[]>("/sources/" + graph.snapshot.id)
  const [search, setSearch] = useState("")
  const [path, setPath] = useState(query.get("path") ?? "")
  const [selectedLines, setSelectedLines] = useState<{ path: string; line: number; end: number } | null>(null)
  const [line, setLine] = useState(() => {
    const requested = Number(query.get("line"))
    return Number.isFinite(requested) && requested >= 1 ? requested : 1
  })
  const firstSymbolFile = files.data && graph.nodes.find(node => node.kind !== "module")?.path
  const focused = path || firstSymbolFile || files.data?.[0] || ""
  const source = useRemote<Source>(focused ? "/sources/" + graph.snapshot.id + "?path=" + encodeURIComponent(focused) : null)
  const hasSource = Boolean(focused)
  useEffect(() => {
    if (hasSource) void loadSourceEditor().catch(() => { /* The lazy boundary handles loading on render. */ })
  }, [hasSource])
  const related = graph.nodes.filter(node => node.path === focused && node.kind !== "module")
  const reviewComponent = related.find(node => node.line === line && node.definition !== false)
  const selection = selectedLines?.path === focused ? selectedLines : null
  const copy = useAction()
  return <div className="page-stack"><Heading title="Code explorer">Read source at revision <code>{graph.snapshot.revision.slice(0, 8)}</code>.</Heading>
    <div className="code-layout"><Panel title="Source files">
      <div className="panel-body"><label className="inline-input"><Search size={16}/><input aria-label="Search files or symbols" placeholder="Search files or symbols" value={search} onChange={event => setSearch(event.target.value)}/></label></div>
      {files.error && <ErrorBox message={files.error} retry={files.refresh}/>}
      <div className="file-tree">{files.data?.filter(item => item.toLowerCase().includes(search.toLowerCase())).map(item =>
        <button className={item === focused ? "selected" : ""} aria-pressed={item === focused} key={item} onClick={() => { setPath(item); setLine(1) }}><FileCode2 size={16}/>{item}</button>)}</div>
      {search && <div className="file-tree symbol-tree">{graph.nodes.filter(node => node.kind !== "module" && node.id.toLowerCase().includes(search.toLowerCase())).slice(0, 30).map(node =>
        <button key={node.id} onClick={() => { setPath(node.path); setLine(node.line) }}><Braces size={15}/>{node.label}</button>)}</div>}
    </Panel><Panel title={focused || "Source"} caption={source.data ? "Read-only source" : undefined}
      action={source.data && <div className="row wrap">
        <Button disabled={copy.busy} onClick={() => void copy.run(async () => { await navigator.clipboard.writeText(source.data?.source || ""); notify("Code copied") })}><Copy size={15}/> Copy code</Button>
        {source.data.url && <a className="button" href={source.data.url} rel="noreferrer" target="_blank">Open GitHub</a>}
      </div>}>
      {source.loading && <Loading/>}{source.error && <ErrorBox message={source.error} retry={source.refresh}/>}
      {copy.error && <ErrorBox message={copy.error}/>}
      {source.data && <>
        <div className="code-toolbar row wrap"><label className="row">Jump to symbol<select aria-label="Jump to symbol" disabled={!related.length}
          value={related.find(node => node.line === line)?.id || ""}
          onChange={event => setLine(related.find(node => node.id === event.target.value)?.line || 1)}>
          <option value="">{related.length ? "Select symbol" : "No indexed symbols"}</option>{related.map(node => <option key={node.id} value={node.id}>{node.label}</option>)}</select></label>
          <NavLink className="button small" to={"/app/simulator?path=" + encodeURIComponent(focused)}>Simulate edit <ArrowRight size={15}/></NavLink></div>
        <Suspense fallback={<Loading label="Loading source editor"/>}>
          <SourceEditor path={source.data.path} key={source.data.path} source={source.data.source} line={line} onLines={setSelectedLines}/>
        </Suspense>
        {related.length > 0 && <div className="panel-body"><h3>Symbols in this file</h3><div className="row wrap">
          {related.slice(0, 30).map(node => <NavLink className="button small" key={node.id} to={"/app/architecture?node=" + encodeURIComponent(node.id) + "&snapshot=" + encodeURIComponent(graph.snapshot.id)}>{node.label}</NavLink>)}
        </div></div>}
      </>}
    </Panel></div>
    {source.data && <ContextExplanation snapshot={graph.snapshot.id}
      title={selection ? "Explain selected code" : reviewComponent ? "Explain selected symbol" : "Explain source line"}
      context={selection ? { area: "code", ...selection } : reviewComponent ? { area: "code", component: reviewComponent.id }
        : { area: "code", path: focused, line, end: line }}/>}
    {!demo && source.data && reviewComponent && <Suspense fallback={<Loading label="Loading component review"/>}>
      <ComponentReview key={reviewComponent.id} component={reviewComponent} source={source.data} snapshot={graph.snapshot.id}/>
    </Suspense>}
  </div>
}
