import { useEffect, useLayoutEffect, useMemo, useRef, useSyncExternalStore, type ComponentRef } from "react"
import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { OrbitControls } from "@react-three/drei/core/OrbitControls.js"
import { Vector3, Quaternion, Object3D, InstancedMesh, Color, type Mesh } from "three"
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js"
import { gsap } from "gsap"
import { layer, type SpatialProps } from "./Spatial"

type Props = SpatialProps & {active:boolean;command:{action:string};compact:boolean;reduced:boolean;explode:boolean;ready:()=>void;failed:()=>void}
type V = [number,number,number]
const up = new Vector3(0,1,0)
function subscribeTheme(update:()=>void) {
  const observer=new MutationObserver(update)
  observer.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]})
  return ()=>observer.disconnect()
}
function palette() {
  const style = getComputedStyle(document.documentElement)
  const token = (key:string) => style.getPropertyValue("--"+key).trim()
  return { body:token("material-body"), rim:token("material-edge"), ink:token("glass-shade").slice(0,7),
    beam:token("node-api"), fill:token("light-fill"), key:token("light-key"), risk:token("danger"),
    accent:token("chart-secondary"), gold:token("node-class"), edge:token("graph-edge"), muted:token("base") }
}
type Paint = ReturnType<typeof palette>
const ring: V[] = [[0,0,0],[-3.6,0,-1.5],[0,0,-3.5],[3.5,0,-1.8],[3.7,0,1.6],[0,0,3.4],[-3.6,0,1.7]]
type Part = {pos:V;size:V;color:string}
function Hardware({kind,c,accent,small}:{kind:string;c:Paint;accent:string;small:boolean}) {
  const ref=useRef<InstancedMesh>(null)
  const parts=useMemo(()=>{
    const pieces:Part[]=[]
    const slab=(pos:V,size:V,color:string)=>pieces.push({pos,size,color})
    slab([0,-.25,0],[1.65,.16,1.46],c.ink)
    slab([0,-.14,0],[1.56,.08,1.37],accent)
    slab([0,-.05,0],[1.6,.15,1.41],c.body)
    slab([0,.045,0],[1.45,.055,1.24],c.rim)
    if(kind==="screen"||kind==="component"){
      slab([0,.55,0],[1.35,.92,.12],c.body)
      slab([0,.55,.07],[1.21,.78,.05],c.ink)
      for(let i=0;i<3;i++) slab([-.16+i*.08,.72-i*.15,.11],[.62+i*.16,.048,.04],i===0?accent:c.rim)
    } else if(kind==="worker"||kind==="module"||kind==="class"){
      for(let i=0;i<3;i++){
        slab([0,.23+i*.3,0],[1.36,.25,1.03],i===1?c.rim:c.body)
        slab([.43,.24+i*.3,.53],[.21,.065,.04],accent)
      }
    } else if(kind==="api"){
      slab([0,.2,0],[1.18,.23,1.04],c.body)
      for(let i=0;i<7;i++)for(const dir of [-1,1])slab([dir*.69,.18,(i-3)*.15],[.21,.07,.06],c.rim)
      slab([0,.33,0],[1.08,.05,.96],accent)
      slab([0,.43,0],[1.13,.16,1.01],c.body)
      for(let i=0;i<3;i++)slab([(i-1)*.2,.53,0],[.09,.03,.52-i*.09],accent)
    } else if(kind!=="model"&&kind!=="database"){
      for(let i=0;i<5;i++)slab([(i-2)*.25,.32,0],[.17,.46+(i%2)*.19,1],i===2?accent:c.body)
    }
    return pieces
  },[kind,c,accent])
  const geometry=useMemo(()=>new RoundedBoxGeometry(1,1,1,1,.09),[])
  useEffect(()=>()=>geometry.dispose(),[geometry])
  useLayoutEffect(()=>{
    const mesh=ref.current!
    const obj=new Object3D()
    parts.forEach(({pos,size,color},i)=>{
      obj.position.set(...pos);obj.scale.set(...size);obj.updateMatrix()
      mesh.setMatrixAt(i,obj.matrix);mesh.setColorAt(i,new Color(color))
    })
    mesh.instanceMatrix.needsUpdate=true
    if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true
    mesh.computeBoundingSphere()
  },[parts])
  return <group scale={small?.64:kind==="api"?1.25:.93}>
    <instancedMesh ref={ref} args={[geometry,undefined,parts.length]}>
      <meshStandardMaterial roughness={.32} metalness={.36}/>
    </instancedMesh>
    {(kind==="database"||kind==="model")&&[0,1,2].map(i=><mesh key={i} position={[0,.23+i*.29,0]}>
      <cylinderGeometry args={[.58,.58,.25,32]}/><meshStandardMaterial color={i===1?accent:c.body} metalness={.25} roughness={.28}/>
    </mesh>)}
    <mesh position={[0,-.36,0]}><cylinderGeometry args={[1.06,1.13,.036,48]}/><meshBasicMaterial color={c.ink} transparent opacity={.27}/></mesh>
  </group>
}

function Channel({a,b,tone,lit,pulse}:{a:Vector3;b:Vector3;tone:string;lit:boolean;pulse:boolean}) {
  const {invalidate}=useThree()
  const bead=useRef<Mesh>(null)
  const dir=b.clone().sub(a).normalize()
  const q=new Quaternion().setFromUnitVectors(up,dir)
  const mid=a.clone().lerp(b,.5)
  useEffect(()=>{
    if(!pulse||!bead.current)return
    const mesh=bead.current, motion={t:1}
    const tween=gsap.to(motion,{t:0,duration:.72,ease:"power1.inOut",onUpdate:()=>{
      mesh.position.lerpVectors(a,b,motion.t);invalidate()
    }})
    return ()=>{tween.kill()}
  },[a,b,pulse,invalidate])
  return <group>
    <mesh position={mid} quaternion={q}><cylinderGeometry args={[lit?.028:.014,lit?.028:.014,a.distanceTo(b),6]}/><meshBasicMaterial color={tone} transparent opacity={lit?1:.55}/></mesh>
    <mesh position={a.clone().lerp(b,.61)} quaternion={q}><coneGeometry args={[.075,.19,7]}/><meshBasicMaterial color={tone}/></mesh>
    {pulse&&<mesh ref={bead} position={b}><sphereGeometry args={[.1,12,8]}/><meshBasicMaterial color={tone}/></mesh>}
  </group>
}

function World({nodes,edges,selected,choose,waves,phase=0,command,reduced,explode,active,ready,failed,labels}:Props & {labels:Map<string,HTMLButtonElement>}) {
  const {camera,gl,invalidate,size}=useThree()
  const theme=useSyncExternalStore(subscribeTheme,()=>document.documentElement.dataset.theme)
  const c=useMemo(palette,[theme])
  useLayoutEffect(()=>invalidate(),[c,invalidate])
  const controls=useRef<ComponentRef<typeof OrbitControls>>(null)
  const positions=useMemo(()=>{
    const width=Math.ceil(Math.sqrt(nodes.length))
    return new Map(nodes.map((n,i)=>{
      const row=Math.floor(i/width)
      const [x,y,z]=waves?ring[i]:[(i%width-(Math.min(width,nodes.length-row*width)-1)/2)*2.2,0,(row-(Math.ceil(nodes.length/width)-1)/2)*2.2]
      const height=explode?({"API":1.7,"Presentation":2.6,"Storage":-1.4,"Data model":-1.4,"Infrastructure":-.75} as Record<string,number>)[layer(n.kind)]??0:0
      return [n.id,new Vector3(x,y+height,z)]
    }))
  },[nodes,waves,explode])
  const selectedPosition=positions.get(selected)
  const fit=Math.max(7,waves?13:Math.ceil(Math.sqrt(nodes.length))*3.1)*Math.max(1,size.height/size.width*1.38)
  const last=useRef<typeof command|null>(null)
  const motion=useRef<gsap.core.Tween|null>(null)
  const initialized=useRef(false)
  useLayoutEffect(()=>{
    const orbit=controls.current
    if(!orbit||!active)return
    const action=last.current!==command?command.action:"focus"
    last.current=command
    const home=action==="fit"||action==="Reset camera"||!initialized.current
    const focus=action==="focus"&&selectedPosition&&!home
    const aim=home?new Vector3():focus?selectedPosition.clone().multiplyScalar(waves?.19:.58):orbit.target.clone()
    const delta=home?new Vector3(.34,.82,1).normalize().multiplyScalar(fit):camera.position.clone().sub(orbit.target)
    if(action.startsWith("Rotate"))delta.applyAxisAngle(up,action.endsWith("left")?-.45:.45)
    if(action.startsWith("Zoom"))delta.multiplyScalar(action.endsWith("in")?.8:1.25)
    if(focus)delta.setLength(fit*(waves?(phase?.9:.98):.86))
    const end=aim.clone().add(delta.clampLength(3,fit*2))
    const start=camera.position.clone(), target=orbit.target.clone(), step={v:0}
    const update=()=>{camera.position.lerpVectors(start,end,step.v);orbit.target.lerpVectors(target,aim,step.v);orbit.update();invalidate()}
    if(reduced||!initialized.current){step.v=1;update()}
    else motion.current=gsap.to(step,{v:1,duration:.52,ease:"power2.out",onUpdate:update})
    initialized.current=true
    return ()=>{motion.current?.kill()}
  },[active,command,selectedPosition,fit,reduced,phase,camera,waves,invalidate])
  useEffect(()=>{
    gl.domElement.dataset.palette = c.body
    const lost=(event:Event)=>{event.preventDefault();failed()}
    gl.domElement.addEventListener("webglcontextlost",lost)
    invalidate()
    return ()=>{gl.domElement.removeEventListener("webglcontextlost",lost)}
  },[gl,failed,invalidate,c])
  const point=useMemo(()=>new Vector3(),[])
  const drawn=useRef(false)
  useFrame(()=>{
    if(!drawn.current){drawn.current=true;ready()}
    for(const [id,el] of labels){
      const p=positions.get(id)
      if(!p)continue
      point.copy(p);point.y-=.68;point.project(camera)
      el.style.transform="translate("+((1+point.x)*size.width/2)+"px,"+((1-point.y)*size.height/2)+"px) translate(-50%,-10%)"
    }
  })
  return <>
    <OrbitControls ref={controls} enabled={active} enableDamping={!reduced} enableZoom={!waves} minDistance={3} maxDistance={fit*2}
      maxPolarAngle={1.5} minPolarAngle={.16} onStart={()=>motion.current?.kill()}/>
    <hemisphereLight args={[c.key,c.fill,1.5]}/>
    <directionalLight position={[4,8,6]} color={c.key} intensity={2.5}/>
    <directionalLight position={[-4,4,-4]} color={c.beam} intensity={2}/>
    <gridHelper args={[22,44,c.edge,c.edge]} position={[0,explode?-2:-.46,0]} material-transparent material-opacity={.13}/>
    {edges.map((e,i)=>{
      const a=positions.get(e.source),b=positions.get(e.target)
      if(!a||!b||a.equals(b))return null
      const depth=waves?.get(e.source)
      const lit=waves?depth!==undefined&&depth<=phase&&waves.get(e.target)===depth-1:e.source===selected||e.target===selected
      return <Channel key={i} a={a} b={b} lit={lit} tone={lit?(waves||e.source===selected?c.beam:c.gold):c.edge}
        pulse={!!waves&&active&&!reduced&&lit&&phase===depth}/>
    })}
    {nodes.map(n=>{
      const focus=n.id===selected, depth=waves?.get(n.id)
      const accent=focus?c.beam:depth!==undefined&&depth<=phase?(depth===1?c.risk:c.gold):
        ({TypeScript:c.accent,TSX:c.accent,JavaScript:c.gold,JSX:c.gold,Python:c.beam} as Record<string,string>)[n.language??""]??c.rim
      return <group key={n.id} position={positions.get(n.id)} onClick={event=>{event.stopPropagation();if(event.delta<6)choose(n.id)}}>
        <Hardware kind={n.kind} c={c} accent={accent} small={!waves}/>
        {(focus||depth!==undefined&&depth<=phase)&&<mesh rotation={[-Math.PI/2,0,0]} position={[0,-.33,0]}>
          <ringGeometry args={waves?[1.38,1.43,64]:[.76,.82,48]}/><meshBasicMaterial color={accent}/>
        </mesh>}
      </group>
    })}
  </>
}

export default function Renderer(props:Props) {
  const labels=useMemo(()=>new Map<string,HTMLButtonElement>(),[])
  return <>
    <Canvas frameloop={props.active?"demand":"never"} dpr={[1,props.compact?1:1.5]} gl={{antialias:!props.compact,alpha:true}}
      camera={{position:[4,8,11],fov:42}}>
      <World {...props} labels={labels}/>
    </Canvas>
    {props.nodes.map(n=>(n.id===props.selected||(!props.compact&&props.nodes.length<=10))&&
      <button key={n.id} className="space-tag" aria-pressed={n.id===props.selected} onClick={()=>props.choose(n.id)}
        ref={el=>{if(el)labels.set(n.id,el);else labels.delete(n.id)}}>{n.label}</button>)}
  </>
}
