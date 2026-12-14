import { lazy, Suspense, useRef, useEffect, useState } from "react"
import { LiquidTabs } from "./LiquidTabs"
import * as m from "motion/react-m"
import { Activity, ArrowDown, ArrowRight, ArrowUpRight, Braces, ChevronRight, CirclePlay, GitBranch, LockKeyhole, Network, Workflow } from "lucide-react"
import { GraphView } from "./GraphView"
import "./ripple.css"
import demo from "./landing-demo.json"
import type { Node } from "./types"
import { Brand, Button, Disclosure, ErrorBox, Flag, NavLink, ThemeToggle, type ThemeControls } from "./ui"
import { useReducedWorkspaceMotion, useReveal } from "./workspace-motion"

const Ripple = lazy(()=>import("./Ripple"))
const changed = new Set(demo.impact.visible)
const traced = new Set(demo.trace.visible)

const features = [
  { name: "RepoMind", title: "Understand the codebase", detail: "Map modules, calls, routes and models back to their source lines.", icon: Network, tone: "cyan" },
  { name: "ImpactTrace", title: "See what a change touches", detail: "Trace direct and indirect dependents before you merge, down to the symbol.", icon: GitBranch, tone: "purple" },
  { name: "IncidentBrain", title: "Follow the failure", detail: "Connect tracebacks and deployment evidence to the same repository revision.", icon: Activity, tone: "signal" },
]

export function Landing({ enter, busy, error, signedIn, dark, setTheme }: ThemeControls & { enter: () => void; busy: boolean; error: string; signedIn: boolean }) {
  const [node, select] = useState<Node>(demo.nodes.find(item => item.id === demo.focus) ?? demo.nodes[0])
  const [tab, setTab] = useState("Architecture")
  const section = useRef<HTMLElement>(null)
  const [loadRipple,setLoadRipple] = useState(false)
  useEffect(()=>{
    if(loadRipple)return
    // A tall viewport can include the chapter heading before any interaction.
    const observer = new IntersectionObserver(entries=>{
      if(entries.at(-1)?.isIntersecting)setLoadRipple(true)
    })
    const start=()=>{if(section.current)observer.observe(section.current)}
    if(window.scrollY>0||location.hash==="#ripple")start()
    else window.addEventListener("scroll",start,{once:true,passive:true})
    return ()=>{observer.disconnect();window.removeEventListener("scroll",start)}
  },[loadRipple])
  const reduced = useReducedWorkspaceMotion()
  const reveal = useReveal()
  const sectionMotion = {
    initial: reduced ? false as const : { opacity: .9, y: 4 },
    whileInView: { opacity: 1, y: 0 },
    viewport: { once: true, amount: .15 },
  }
  const links = import.meta.env.VITE_GITHUB_URL
  return <div className="landing">
    <a className="skip-link" href="#page-main">Skip to content</a>
    <header className="marketing-nav"><div className="marketing-inner">
      <Brand/>
      <nav aria-label="Product" className="marketing-links"><a href="#engines">Product</a><a href="#workflow">Workflow</a><a href="#faq">FAQ</a><ThemeToggle dark={dark} setTheme={setTheme}/></nav>
      <div className="row auth-actions"><NavLink to={signedIn ? "/app" : "/login"} className="text-link">{signedIn ? "Workspace" : "Sign in"}</NavLink>
        {signedIn || import.meta.env.VITE_REGISTRATION_MODE !== "disabled" ?
          <NavLink to={signedIn ? "/app" : "/register"} className="button primary small">Get started <ArrowUpRight size={15}/></NavLink> :
          <Button variant="primary" className="small" onClick={enter} disabled={busy}>Get started <ArrowUpRight size={15}/></Button>}</div>
    </div></header>
    <main id="page-main" tabIndex={-1}>
      <section className="hero marketing-inner">
        <m.div className="hero-copy" {...reveal}>
          <div className="hero-kicker"><Workflow size={15}/> Software engineering workspace</div>
          <h1>Trace changes<br/> <em>to the source.</em></h1>
          <p>Map dependencies across Python, JavaScript, TypeScript, Java, C and C++, review the reach of a proposed change, and follow production errors back to the code.</p>
          <div className="hero-actions">
            <Button variant="primary" onClick={enter} disabled={busy}><CirclePlay size={19}/>{busy ? "Opening workspace…" : "Explore live demo"}<ArrowRight size={17}/></Button>
            <a className="button" href="#ripple">See how it works <ArrowDown size={15}/></a>
          </div>
          {error && <ErrorBox message={error}/>}
          <div className="hero-legend"><span><span className="dot cyan"/> Static AST analysis</span><span><LockKeyhole size={13}/> Source stays read-only</span></div>
        </m.div>
        <div className="hero-preview">
          <div className="preview-window">
            <div className="preview-top"><div className="row"><GitBranch size={15}/><strong>checkout-service</strong><code>{demo.revision}</code></div><Flag tone="purple">Demo data</Flag></div>
            <div className="preview-options"><LiquidTabs label="Demo view" value={tab} onChange={setTab}
              options={["Architecture", "Change impact", "Incident"].map(value => ({ value, label: value }))}/></div>
            <GraphView compact nodes={demo.nodes} edges={demo.edges} selected={node.id} onSelect={select}
              highlighted={tab === "Change impact" ? changed : tab === "Incident" ? traced : undefined}/>
            <div className="preview-evidence" aria-live="polite">
              <div className="feature-icon cyan"><Braces size={18}/></div>
              <div><b>{node.label}</b><span>{node.path}:{node.line}–{node.end}</span></div>
            </div>
            {tab === "Change impact" && <p className="preview-finding">A change to <code>{demo.focus.split(".").at(-1)}</code> reaches {demo.impact.affected} components in this revision.</p>}
            {tab === "Incident" && <p className="preview-finding"><strong>{demo.trace.exception}</strong> at <code>{demo.trace.path}:{demo.trace.line}</code></p>}
          </div>
        </div>
      </section>
      <section ref={section} id="ripple" className="marketing-inner" aria-label="Dependency Ripple">
        <span className="eyebrow">DEPENDENCY RIPPLE · INTERACTIVE EXAMPLE</span>
        <h2>What changes when you edit one service?</h2>
        {!loadRipple&&<div className="ripple-invite">
          <p>Trace a checkout change through seven connected modules. Follow the links in the dependency map and review the affected callers.</p>
          <Button onClick={()=>setLoadRipple(true)}>Open interactive example</Button>
        </div>}
        {loadRipple&&<Suspense fallback={<p>Loading interactive example…</p>}><Ripple enter={enter} busy={busy}/></Suspense>}
      </section>
      <m.section id="engines" className="marketing-inner engines" {...sectionMotion}>
        <div className="subheading"><div><span className="eyebrow">THE THREE ENGINES</span><h2>One repository. Three ways to investigate.</h2></div><p>Each engine works from the same versioned dependency graph.</p></div>
        <div className="engine-grid">{features.map(feature => <article className="engine-card" key={feature.name}>
          <div className={"feature-icon " + feature.tone}><feature.icon size={21}/></div>
          <span className="eyebrow">{feature.name}</span><h3>{feature.title}</h3><p>{feature.detail}</p>
        </article>)}</div>
      </m.section>
      <m.section id="workflow" className="marketing-inner workflow" {...sectionMotion}>
        <div><span className="eyebrow">FROM SOURCE TO EVIDENCE</span><h2>Follow an issue across the stack.</h2><p>The sample workspace includes a checkout failure you can trace yourself.</p>
          <Button variant="primary" onClick={enter} disabled={busy}>Open demo workspace <ChevronRight size={16}/></Button></div>
        <ol>{[
          ["Connect a revision", "Import an authorized GitHub repository or a source ZIP."],
          ["Trace the change", "Inspect affected symbols, test a proposed edit, and see the paths that connect them."],
          ["Investigate the logs", "Match error frames to the source and export the evidence as a PDF."],
        ].map(([title, detail], index) => <li key={title}><span>{index + 1}</span><div><b>{title}</b><p>{detail}</p></div></li>)}</ol>
      </m.section>
      <m.section id="faq" className="marketing-inner faq" {...sectionMotion}>
        <h2>Frequently asked questions</h2>
        <Disclosure title="What can I analyze?"><p>Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++ from an authorized GitHub repository or ZIP archive. Java and native results use static syntax and project evidence. Runtime dispatch, native build settings and some headers can remain unresolved. Each scan records the revision you analyzed.</p></Disclosure>
        <Disclosure title="How do you use my source and logs?"><p>The backend parses source without executing it. It stores bounded source snapshots and redacted log records. Optional Gemini explanations require an explicit opt-in and use selected evidence from public or demo workspaces.</p></Disclosure>
        <Disclosure title="How should I interpret a change score?"><p>It's a heuristic based on dependency paths, affected components and contract changes. Inspect the listed evidence and run the relevant tests before merging.</p></Disclosure>
        <Disclosure title="What powers the workspace?"><p>React and TypeScript in the browser, Python and SQLAlchemy on the backend, and PostgreSQL in the hosted configuration. Analysis uses Python and TypeScript syntax trees, committed revisions and parsed log records.</p></Disclosure>
      </m.section>
    </main>
    <footer className="marketing-footer"><div className="marketing-inner row between"><Brand/><a className="text-link" href="#workflow">Workflow</a>{links && <a className="text-link" href={links} rel="noreferrer" target="_blank">GitHub <ArrowUpRight size={14}/></a>}</div></footer>
  </div>
}
