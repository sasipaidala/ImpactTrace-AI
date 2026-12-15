import { useEffect, useState } from "react"
import { Button } from "./ui"
import { useReducedWorkspaceMotion } from "./workspace-motion"

export function Playback({label,index,last,seek}:{label:string;index:number;last:number;seek:(v:number)=>void}) {
  const [running,setRunning]=useState(false)
  const [speed,setSpeed]=useState(1)
  const reduced=useReducedWorkspaceMotion()
  useEffect(()=>{
    if (!running || reduced || index>=last) { setRunning(false);return }
    const stop=()=>{if(document.hidden)setRunning(false)}
    document.addEventListener("visibilitychange",stop)
    const timer=setTimeout(()=>seek(index+1),1250 / speed)
    return ()=>{clearTimeout(timer);document.removeEventListener("visibilitychange",stop)}
  },[index,last,running,reduced,seek,speed])
  if(last<1)return null
  function move(next:number){setRunning(false);seek(next)}
  return <div className="row wrap graph-caption">
    {!reduced&&<Button onClick={()=>{if(index>=last)seek(0);setRunning(!running)}}>{running?"Pause":"Play"} {label}</Button>}
    <Button aria-label={"Previous "+label} disabled={!index} onClick={()=>move(index-1)}>Back</Button>
    <input style={{width:"min(135px, 100%)"}} type="range" aria-label={label+" position"} min={0} max={last} value={index} onChange={e=>move(Number(e.target.value))}/>
    <Button aria-label={"Next "+label} disabled={index>=last} onClick={()=>move(index+1)}>Step</Button>
    <Button disabled={index===last} onClick={()=>move(last)}>Show all</Button>
    {label === "workflow" && <Button onClick={()=>move(0)}>Reset playback</Button>}
    {label === "workflow" && <label>Speed<select value={speed} onChange={event=>setSpeed(Number(event.target.value))}>
      <option value={0.5}>0.5×</option><option value={1}>1×</option><option value={2}>2×</option>
    </select></label>}
    <span aria-live="polite">{index+1} / {last+1}</span>
  </div>
}
