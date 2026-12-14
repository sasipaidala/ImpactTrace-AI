import { Component, lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react"
import type { Node, Edge } from "./types"
import { Button } from "./ui"
import { useMediaQuery, useReducedWorkspaceMotion } from "./workspace-motion"

const Renderer = lazy(() => import("./Renderer"))
export type SpatialProps = {
  nodes: Node[]; edges: Edge[]; selected: string; choose: (id: string) => void
  waves?: Map<string, number>; phase?: number; onFallback?: () => void
}
class SceneBoundary extends Component<{children: ReactNode; fallback: () => void}, {failed: boolean}> {
  state = {failed:false}
  static getDerivedStateFromError() { return {failed:true} }
  componentDidCatch() { this.props.fallback() }
  render() { return this.state.failed ? null : this.props.children }
}

export function useVisible() {
  const ref = useRef<HTMLDivElement>(null)
  const [active,setActive] = useState(false)
  useEffect(() => {
    let visible = false
    const sync = () => setActive(visible && !document.hidden)
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync() })
    if (ref.current) observer.observe(ref.current)
    document.addEventListener("visibilitychange",sync)
    return () => { observer.disconnect(); document.removeEventListener("visibilitychange",sync) }
  },[])
  return {ref,active}
}

export function Spatial(props: SpatialProps) {
  const {nodes,edges,selected,choose,waves,phase=0} = props
  const [failed,setFailed] = useState(false)
  const [neighbors,setNeighbors] = useState(false)
  const [explode,setExplode] = useState(false)
  const [command,send] = useState({action:"fit"})
  const {ref,active} = useVisible()
  const [ready,setReady] = useState(false)
  const [mounted,setMounted] = useState(false)
  const compact = useMediaQuery("(max-width: 700px)")
  const reduced = useReducedWorkspaceMotion()
  const subset = useMemo(() => {
    const near = new Set([selected])
    if (neighbors) for(const edge of edges) {
      if(edge.source===selected) near.add(edge.target)
      if(edge.target===selected) near.add(edge.source)
    }
    const list = neighbors ? nodes.filter(n=>near.has(n.id)) : nodes
    const visible = new Set(list.map(n=>n.id))
    return {nodes:list,edges:edges.filter(e=>visible.has(e.source)&&visible.has(e.target))}
  },[nodes,edges,neighbors,selected])
  const over = subset.nodes.length>40 || subset.edges.length>120
  useEffect(()=>{
    if(!active || mounted || over) return
    try {
      if (!window.WebGL2RenderingContext) throw Error()
      setMounted(true)
    } catch { setFailed(true) }
  },[active,mounted,over])
  useEffect(()=>{
    if(!mounted||ready||!active||failed)return
    const timeout=setTimeout(()=>setFailed(true),12000)
    return ()=>clearTimeout(timeout)
  },[mounted,ready,active,failed])
  const fallback = failed || over
  const current = nodes.find(n=>n.id===selected)
  return <div ref={ref} className="spatial" data-ready={ready&&!fallback} aria-label="Spatial architecture">
    <div className="space-toolbar row wrap">
      <select aria-label={waves?"Illustrative component":"Spatial component"} value={selected} onChange={e=>choose(e.target.value)}>
        {nodes.map(n=><option key={n.id} value={n.id}>{waves?n.label:n.id}</option>)}
      </select>
      {!waves && <Button aria-pressed={neighbors} onClick={()=>setNeighbors(!neighbors)}>Neighbors</Button>}
      {!fallback && <>
        <Button aria-pressed={explode} onClick={()=>setExplode(!explode)}>Separate layers</Button>
        {["Rotate left","Rotate right","Zoom in","Zoom out","Reset camera"].map((a,i)=>
          <Button key={a} aria-label={a} title={a} onClick={()=>send({action:a})}>{["↶","↷","+","−","Fit"][i]}</Button>)}
      </>}
    </div>
    {fallback ? <div className="space-static">
      <p role="status">{over?"This view exceeds 40 nodes or 120 links. Narrow the filters or use 2D.":"3D unavailable. Use the component list and evidence."}</p>
      {props.onFallback && <Button onClick={props.onFallback}>Return to 2D</Button>}
      <div className="row wrap">{subset.nodes.map(n=><Button key={n.id} aria-pressed={n.id===selected} onClick={()=>choose(n.id)}>
        {n.label} {waves && (waves.get(n.id)??Infinity)<=phase && n.id!==selected ? "· affected":""}</Button>)}</div>
    </div> : <div className="stage">
      {!ready && <div className="stage-loader" role="status">Preparing architecture…</div>}
      {mounted && <SceneBoundary fallback={()=>setFailed(true)}><Suspense fallback={null}>
        <Renderer {...props} {...subset} active={active} command={command} compact={compact} reduced={reduced} explode={explode}
          failed={()=>setFailed(true)} ready={()=>setReady(true)}/>
      </Suspense></SceneBoundary>}
    </div>}
    {!fallback && <div className="space-caption">{waves?"Drag to orbit · select a module":<>{subset.nodes.length} nodes · {subset.edges.length} links on this page · {current?.language ?? "Python"} · {layer(current?.kind)} · Drag to orbit, Shift-drag to pan</>}</div>}
  </div>
}

export function layer(kind?: string) {
  return ({api:"API",component:"Presentation",model:"Data model",screen:"Presentation",database:"Storage",worker:"Infrastructure"} as Record<string,string>)[kind??""] ?? "Unclassified"
}
