import { useMemo, useState } from "react"
import { GitBranch } from "lucide-react"
import { useRemote } from "./hooks"
import type { Commit, Impact, Snapshot } from "./types"
import { Button, Empty, ErrorBox, Flag, Heading, Loading, NavLink, Panel, utc } from "./ui"

export function History({ snapshot, choose }: { snapshot: Snapshot; choose: (id: string) => void }) {
  const history = useRemote<{ snapshots: Snapshot[]; commits: Commit[]; impacts: Impact[] }>("/history/" + snapshot.id)
  const [left, setLeft] = useState("")
  const [right, setRight] = useState("")
  const results = useMemo(() => [left, right].map(id => history.data?.impacts.find(item => item.id === id)), [left, right, history.data])
  return <div className="page-stack"><Heading title="Analysis history">Inspect stored revisions, commit metadata and previous analyses.</Heading>
    {history.loading && <Loading/>}{history.error && <ErrorBox message={history.error} retry={history.refresh}/>}
    {history.data && <>
      <div className="split"><Panel title="Snapshots"><div className="record-list">{history.data.snapshots.map(item => <div className="record" key={item.id}>
        <GitBranch size={17}/><div className="record-main"><b>{item.branch} · <code>{item.revision.slice(0, 8)}</code></b><small>{utc(item.created)} · {item.files} files</small></div>
        <Button disabled={snapshot.id === item.id} onClick={() => choose(item.id)}>{snapshot.id === item.id ? "Selected" : "Switch"}</Button></div>)}</div></Panel>
      <Panel title="Commit evidence"><div className="record-list">{history.data.commits.length ? history.data.commits.map(commit => <div className="record" key={commit.sha}>
        <code>{commit.sha.slice(0, 8)}</code><div className="record-main"><b>{commit.message}</b><small>{utc(commit.timestamp)}</small></div></div>) :
        <Empty title="No Git history">ZIP snapshots contain source without commit metadata.</Empty>}</div></Panel></div>
      <Panel title="Compare analyses" caption="Select two saved results to compare scores and dependent counts.">
        <div className="split panel-body">{[left, right].map((value, index) => <div className="form" key={index}>
          <label>{index === 0 ? "First analysis" : "Second analysis"}<select value={value} onChange={event => (index === 0 ? setLeft : setRight)(event.target.value)}>
            <option value="">Select analysis</option>{history.data?.impacts.map(item => <option key={item.id} value={item.id}>{item.title} · {utc(item.created)}</option>)}</select></label>
          {results[index] && <div className="inline-finding"><b>{results[index]?.result.score}/100</b> · {results[index]?.result.direct} direct · {results[index]?.result.indirect} indirect</div>}
        </div>)}</div>
      </Panel>
      <Panel title="Saved change analyses"><div className="record-list">{history.data.impacts.length ? history.data.impacts.map(item => <div className="record" key={item.id}>
        <Flag tone="purple">{item.result.score}/100</Flag><div className="record-main"><b>{item.title}</b><small>{item.kind} · {utc(item.created)}</small></div>
        <NavLink className="button small" to={"/app/impact?id=" + item.id + "&snapshot=" + item.snapshot_id}>Open analysis</NavLink></div>) :
        <Empty title="No saved analyses"/>}</div></Panel>
    </>}
  </div>
}
