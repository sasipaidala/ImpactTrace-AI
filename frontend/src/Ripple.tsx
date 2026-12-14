import { useEffect, useMemo, useRef, useState } from "react"
import { gsap } from "gsap"
import { GraphView } from "./GraphView"
import { useReducedWorkspaceMotion } from "./workspace-motion"
import { Button } from "./ui"

const parts = [
  ["Gateway","api","Routes checkout requests to the application service."],
  ["Storefront","screen","Sends checkout requests from the browser."],
  ["Identity","module","Validates the session at the gateway."],
  ["Orders","module","Validates the cart and records each order."],
  ["Ledger","database","Stores the transaction and order state."],
  ["Queue","worker","Reads completed orders for background processing."],
  ["Rules","function","Shares order limits with the service and worker."],
]
const nodes = parts.map(([label,kind])=>({id:label,label,kind,module:label,line:1,end:1,path:""}))
const edges = [[1,0],[0,2],[0,3],[3,4],[5,4],[5,6],[3,6]].map(([a,b])=>({
  source:nodes[a].id,target:nodes[b].id,kind:"illustration",path:"",line:1,certainty:"illustrative"
}))
export default function Ripple({enter,busy}:{enter:()=>void;busy:boolean}) {
  const [source,select]=useState("Orders")
  const [phase,step]=useState(0)
  const [started,setStarted]=useState(false)
  const [playing,play]=useState(false)
  const reduced=useReducedWorkspaceMotion()
  const ref = useRef<HTMLDivElement>(null)
  const timeline=useRef<gsap.core.Timeline|null>(null)
  const waves=useMemo(()=>{
    const depths=new Map([[source,0]])
    for(const [id,d] of depths)for(const edge of edges)
      if(edge.target===id&&!depths.has(edge.source))depths.set(edge.source,d+1)
    return depths
  },[source])
  const end=Math.max(...waves.values())+1
  const affected=[...waves].filter(([,d])=>d>0&&d<=phase)
  useEffect(()=>{
    const t=gsap.timeline({paused:true,onComplete:()=>play(false)})
    for(let i=1;i<=end;i++) t.call(()=>step(i),[],.24+(i-1)*1.02)
    timeline.current=t
    return ()=>{t.kill();timeline.current=null}
  },[end,source])
  useEffect(()=>{
    if(reduced && playing){step(end);play(false)}
    else if(playing)timeline.current?.play()
    else timeline.current?.pause()
  },[playing,reduced,end])
  function choose(id:string) {timeline.current?.pause(0);play(false);setStarted(false);select(id);step(0)}
  return <div ref={ref} className="ripple">
    <div className="ripple-deck">
      <div className="ripple-graph"><GraphView nodes={nodes} edges={edges} compact selected={source} onSelect={node=>choose(node.id)} highlighted={new Set(affected.map(([id])=>id))}/></div>
      <aside className="ripple-panel">
        <label>Illustrative component<select value={source} onChange={event=>choose(event.target.value)}>{parts.map(([id])=><option key={id}>{id}</option>)}</select></label>
        <h3>{source}</h3>
        <p>{parts.find(p=>p[0]===source)?.[2]}</p>
        <div className="row wrap">
          {!reduced&&<Button variant="primary" onClick={()=>{
            if(phase===end){timeline.current?.pause(0);step(0)}
            setStarted(true)
            play(!playing)
          }}>{playing?"Pause ripple":phase===end?"Replay ripple":started?"Resume ripple":"Play ripple"}</Button>}
          <Button onClick={()=>{play(false);timeline.current?.pause();step(end)}}>Instant results</Button>
          <Button onClick={()=>choose("Orders")}>Reset ripple</Button>
        </div>
        <div aria-live="polite" className="wave-results">
          {phase===0?<p>Select a module and trace a proposed change back to its callers.</p>:<>
            <strong>{affected.length} potential {affected.length===1?"dependent":"dependents"}{phase<end?" so far":""}</strong>
            {affected.map(([id,d])=><div className="row between" key={id}><span>{id}</span><small>{d===1?"Direct · review":"Indirect · hop "+d}</small></div>)}
            <small>Illustrative reach only. Verify contracts and source before deciding risk.</small>
          </>}
        </div>
      </aside>
    </div>
    <Button disabled={busy} onClick={enter}>Explore the demo</Button>
  </div>
}
