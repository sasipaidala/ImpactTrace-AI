import { lazy, Suspense, useState } from "react"
import { ArrowRight, GitPullRequest } from "lucide-react"
import { Orbit } from "./Orbit"
import { api, payload } from "./api"
import { useAction } from "./hooks"
import type { Impact, Repo, Snapshot } from "./types"
import { Button, Empty, ErrorBox, Heading, Loading, NavLink, Panel } from "./ui"
import { LiquidTabs } from "./LiquidTabs"

const ImpactResult = lazy(() => import("./ImpactResult").then(module => ({ default: module.ImpactResult })))

export function PullRequests({ repo, snapshot }: { repo: Repo; snapshot: Snapshot }) {
  const [mode, setMode] = useState("pull-request")
  const [result, setResult] = useState<Impact | null>(null)
  const action = useAction()
  const available = repo.origin === "github"
  return <div className="page-stack"><Heading title="Pull request analyzer">Compare Git revisions and find affected Python components.</Heading>
    {!available ? <Panel><Empty title="Connect a GitHub repository" action={<NavLink to="/app/repositories" className="button">Open repositories <ArrowRight size={16}/></NavLink>}>
      GitHub commit, comparison and pull request analysis require a GitHub repository.
    </Empty></Panel> :
      <Panel title="Analyze GitHub revisions" caption={repo.name}>
        <div className="panel-body">
          <LiquidTabs label="Revision type" value={mode} onChange={setMode} disabled={action.busy} options={[
            { value: "pull-request", label: "Pull request" }, { value: "commit", label: "Single commit" },
            { value: "compare", label: "Compare commits" },
          ]}/>
          <form className="form section-gap" onSubmit={event => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            void action.run(async () => {
              const data = Object.fromEntries([...form.entries()].filter(([, value]) => value !== ""))
              setResult(await api<Impact>("/pull-requests/" + snapshot.id, payload({ ...data, mode })))
            })
          }}>
            {mode === "pull-request" ? <label>Pull request number<input name="number" type="number" min={1} required/></label> : <>
              {mode === "compare" && <label>Base reference<input name="base" required placeholder="Branch or SHA"/></label>}
              <label>{mode === "commit" ? "Commit reference" : "Head reference"}<input name="head" required placeholder="Branch or SHA"/></label>
            </>}
            {repo.private && <label>Repository read token<input name="token" type="password" autoComplete="off" required/></label>}
            {action.error && <ErrorBox message={action.error}/>}
            <Button variant="primary" disabled={action.busy}>{action.busy ? <Orbit/> : <GitPullRequest size={16}/>}{action.busy ? "Reading revisions…" : "Analyze revisions"}</Button>
          </form>
        </div>
      </Panel>}
    {result && <Suspense fallback={<Loading label="Loading comparison"/>}><ImpactResult impact={result}/></Suspense>}
  </div>
}
