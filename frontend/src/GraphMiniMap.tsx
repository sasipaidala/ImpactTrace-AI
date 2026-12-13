import { memo, useEffect, useId, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from "react"
import { getSmoothStepPath, Panel, Position, useReactFlow, useViewport, useViewportStore, type Edge } from "@xyflow/react"
import { ChevronDown, ChevronUp, Maximize2, Minimize2 } from "lucide-react"
import { nodeAppearance, TraceNodeContent, TRACE_EDGE_ROUTE, TRACE_HANDLE_SIZE, TRACE_MAX_ZOOM, TRACE_MIN_ZOOM, TRACE_NODE_RADIUS, type TraceNode } from "./graph-appearance"
import { NODE_H, NODE_W } from "./graph-model"

type Point = { x: number; y: number }
type Stroke = { id: string; path: string; active: boolean; style?: CSSProperties }
type FitOptions = NonNullable<Parameters<ReturnType<typeof useReactFlow>["fitView"]>[0]>
export type MinimapControls = {
  collapsed: boolean
  enlarged: boolean
  toggleVisibility: () => void
  toggleSize: () => void
}

export function minimapSize(narrow: boolean, enlarged: boolean) {
  if (narrow) return enlarged ? { width: 252, height: 132 } : { width: 232, height: 120 }
  return enlarged ? { width: 356, height: 176 } : { width: 320, height: 156 }
}

const padding = TRACE_EDGE_ROUTE.offset + 16
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y)
const midpoint = (a: Point, b: Point) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value))

function miniatureEdges(nodes: Map<string, TraceNode>, edges: Edge[]): Stroke[] {
  return edges.flatMap(edge => {
    const source = nodes.get(edge.source)?.position
    const target = nodes.get(edge.target)?.position
    if (!source || !target) return []
    const sourceSide = edge.sourceHandle === "left-out" ? Position.Left : Position.Right
    const targetSide = edge.targetHandle === "right-in" ? Position.Right : Position.Left
    const anchor = (x: number, side: Position) => x + (side === Position.Right ? NODE_W - 1 + TRACE_HANDLE_SIZE / 2 : 1 - TRACE_HANDLE_SIZE / 2)
    const [path] = getSmoothStepPath({
      sourceX: anchor(source.x, sourceSide), sourceY: source.y + NODE_H / 2, sourcePosition: sourceSide,
      targetX: anchor(target.x, targetSide), targetY: target.y + NODE_H / 2, targetPosition: targetSide,
      ...TRACE_EDGE_ROUTE,
    })
    return [{ id: edge.id, path, active: edge.style?.stroke === "var(--graph-active)", style: edge.style }]
  })
}

const Scene = memo(function Scene({ nodes, paths, scale, markerId }: {
  nodes: TraceNode[]; paths: Stroke[]; scale: number; markerId: string
}) {
  const cardWidth = NODE_W * scale
  const showName = cardWidth >= 35 && NODE_H * scale >= 13
  const showType = NODE_H * scale >= 28
  const namePixels = cardWidth >= 48 ? 8.5 : 7.5
  const labelStyle = showName ? {
    "--trace-name-size": Math.max(12, namePixels / scale) + "px",
    "--trace-kind-size": Math.max(9, 6 / scale) + "px",
  } as CSSProperties : undefined
  const arrowSize = Math.max(9, 2.8 / scale)

  return <>
    <defs>
      {[false, true].map(active => <marker key={String(active)} id={markerId + (active ? "-active" : "")}
        viewBox="0 0 10 10" refX="9" refY="5" markerWidth={arrowSize} markerHeight={arrowSize} markerUnits="userSpaceOnUse" orient="auto">
        <path d="M 0 0 L 10 5 L 0 10 Z" fill={active ? "var(--graph-active)" : "var(--graph-edge)"}/>
      </marker>)}
    </defs>
    <g aria-hidden="true" className="trace-minimap-links">
      {paths.map(edge => <path key={edge.id} data-edge-id={edge.id} d={edge.path} className="trace-minimap-link"
        fill="none" vectorEffect="non-scaling-stroke" style={{ ...edge.style,
          strokeWidth: edge.active ? .95 : .65,
          strokeDasharray: edge.style?.strokeDasharray ? "2 1.6" : undefined,
        }} markerEnd={"url(#" + markerId + (edge.active ? "-active" : "") + ")"}/>)}
    </g>
    {nodes.map(node => {
      const { x, y } = node.position
      const emphasized = Boolean(node.selected || node.data.emphasized)
      const { border, highlight } = nodeAppearance(node.data.kind, emphasized)
      return <g key={node.id} transform={"translate(" + x + " " + y + ")"} data-mini-node={node.id}
        className={"trace-minimap-node" + (node.selected ? " selected" : "")}>
        <title>{node.id}</title>
        {emphasized && <rect className="trace-minimap-highlight" x={-1} y={-1} width={NODE_W + 2} height={NODE_H + 2}
          rx={TRACE_NODE_RADIUS + 1} fill="none" stroke={highlight} strokeWidth="2" vectorEffect="non-scaling-stroke"/>}
        <rect className="trace-minimap-body" x={.5} y={.5} width={NODE_W - 1} height={NODE_H - 1}
          rx={TRACE_NODE_RADIUS} stroke={border} strokeWidth={node.selected ? 1 : .65} vectorEffect="non-scaling-stroke"
          fill={node.selected ? "var(--trace-node-selected-surface)" : "var(--trace-node-surface)"}/>
        {showName ? <foreignObject x={10} y={0} width={NODE_W - 20} height={NODE_H} pointerEvents="none">
          <div className="trace-minimap-face">
            <TraceNodeContent name={node.data.name} kind={node.data.kind} showType={showType} style={labelStyle}/>
          </div>
        </foreignObject> : <rect className="trace-minimap-indicator" fill={nodeAppearance(node.data.kind, false).tone}/>}
        {showName && <>
          <circle className="trace-minimap-handle" cx={1} cy={NODE_H / 2} r={TRACE_HANDLE_SIZE / 2}/>
          <circle className="trace-minimap-handle" cx={NODE_W - 1} cy={NODE_H / 2} r={TRACE_HANDLE_SIZE / 2}/>
        </>}
      </g>
    })}
  </>
})

const ViewportOutline = memo(function ViewportOutline({ left, top, right, bottom, scale, canvasWidth, canvasHeight }: {
  left: number; top: number; right: number; bottom: number; scale: number; canvasWidth: number; canvasHeight: number
}) {
  const viewport = useViewport()
  const inset = 1 / Math.max(.01, scale)
  const x1 = clamp(-viewport.x / viewport.zoom, left + inset, right - inset)
  const y1 = clamp(-viewport.y / viewport.zoom, top + inset, bottom - inset)
  const x2 = clamp((canvasWidth - viewport.x) / viewport.zoom, left + inset, right - inset)
  const y2 = clamp((canvasHeight - viewport.y) / viewport.zoom, top + inset, bottom - inset)
  const viewportPath = "M" + x1 + " " + y1 + "H" + x2 + "V" + y2 + "H" + x1 + "Z"

  return <path className="react-flow__minimap-mask trace-minimap-viewport" d={viewportPath} vectorEffect="non-scaling-stroke"/>
})

export function GraphMiniMap({ nodes, edges, selected, size, controls, fitOptions, onSelect }: {
  nodes: TraceNode[]
  edges: Edge[]
  selected?: string
  size: ReturnType<typeof minimapSize>
  controls: MinimapControls
  fitOptions: FitOptions
  onSelect: (id: string) => void
}) {
  const svgRef = useRef<SVGSVGElement>(null)
  const pointers = useRef(new Map<number, Point>())
  const drag = useRef<{ start: Point; node?: string; offset: Point; moved: boolean } | null>(null)
  const pinch = useRef<{ span: number; zoom: number } | null>(null)
  const id = useId()
  const { fitView, getViewport, setCenter } = useReactFlow()
  const canvasWidth = useViewportStore(state => state.width)
  const canvasHeight = useViewportStore(state => state.height)
  const { width, height } = size
  const { collapsed, enlarged, toggleVisibility, toggleSize } = controls
  const [svgWidth, setSvgWidth] = useState(width)

  const scene = useMemo(() => {
    const left = Math.min(...nodes.map(node => node.position.x)) - padding
    const top = Math.min(...nodes.map(node => node.position.y)) - padding
    const right = Math.max(...nodes.map(node => node.position.x + NODE_W)) + padding
    const bottom = Math.max(...nodes.map(node => node.position.y + NODE_H)) + padding
    const lookup = new Map(nodes.map(node => [node.id, node]))
    return { left, top, right, bottom, lookup }
  }, [nodes])
  const paths = useMemo(() => collapsed ? [] : miniatureEdges(scene.lookup, edges), [scene.lookup, edges, collapsed])

  useEffect(() => {
    const svg = svgRef.current
    if (!svg) return
    const observer = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width > 0) setSvgWidth(entry.contentRect.width)
    })
    observer.observe(svg)
    return () => observer.disconnect()
  }, [])

  function worldAt(point: Point) {
    const matrix = svgRef.current?.getScreenCTM()
    if (!matrix) return null
    return new DOMPoint(point.x, point.y).matrixTransform(matrix.inverse())
  }

  function center(point: Point, zoom = getViewport().zoom) {
    void setCenter(point.x, point.y, { zoom: clamp(zoom, TRACE_MIN_ZOOM, TRACE_MAX_ZOOM) })
  }

  useEffect(() => {
    const svg = svgRef.current
    if (!svg) return
    function wheel(event: WheelEvent) {
      const matrix = svg?.getScreenCTM()
      if (!matrix) return
      event.preventDefault()
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse())
      const steps = event.deltaMode ? event.deltaY * 16 : event.deltaY
      const zoom = clamp(getViewport().zoom * Math.exp(-steps * .002), TRACE_MIN_ZOOM, TRACE_MAX_ZOOM)
      void setCenter(point.x, point.y, { zoom })
    }
    svg.addEventListener("wheel", wheel, { passive: false })
    return () => svg.removeEventListener("wheel", wheel)
  }, [getViewport, setCenter])

  function begin(event: PointerEvent<SVGSVGElement>) {
    if (event.button !== 0) return
    const point = { x: event.clientX, y: event.clientY }
    const world = worldAt(point)
    if (!world || pointers.current.size >= 2) return
    event.currentTarget.setPointerCapture(event.pointerId)
    pointers.current.set(event.pointerId, point)
    const current = getViewport()
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()]
      pinch.current = { span: Math.max(1, distance(a, b)), zoom: current.zoom }
      drag.current = null
      return
    }
    const left = -current.x / current.zoom
    const top = -current.y / current.zoom
    const viewW = canvasWidth / current.zoom
    const viewH = canvasHeight / current.zoom
    const inside = world.x >= left && world.x <= left + viewW && world.y >= top && world.y <= top + viewH
    const node = event.target instanceof Element ? event.target.closest("[data-mini-node]")?.getAttribute("data-mini-node") : null
    drag.current = {
      start: point, node: node ?? undefined, moved: false,
      offset: inside ? { x: world.x - left - viewW / 2, y: world.y - top - viewH / 2 } : { x: 0, y: 0 },
    }
  }

  function move(event: PointerEvent<SVGSVGElement>) {
    if (!pointers.current.has(event.pointerId)) return
    const point = { x: event.clientX, y: event.clientY }
    pointers.current.set(event.pointerId, point)
    if (pinch.current && pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()]
      const world = worldAt(midpoint(a, b))
      if (world) center(world, pinch.current.zoom * distance(a, b) / pinch.current.span)
    } else if (drag.current && (drag.current.moved || distance(drag.current.start, point) > 3)) {
      drag.current.moved = true
      const world = worldAt(point)
      if (world) center({ x: world.x - drag.current.offset.x, y: world.y - drag.current.offset.y })
    }
  }

  function finish(event: PointerEvent<SVGSVGElement>) {
    if (!pointers.current.delete(event.pointerId)) return
    const gesture = drag.current
    drag.current = null
    pinch.current = null
    if (!gesture || gesture.moved || event.type !== "pointerup") return
    const node = gesture.node && scene.lookup.get(gesture.node)
    if (node) {
      onSelect(node.id)
      center({ x: node.position.x + NODE_W / 2, y: node.position.y + NODE_H / 2 })
    } else {
      const world = worldAt({ x: event.clientX, y: event.clientY })
      if (world) center(world)
    }
  }

  function navigate(event: KeyboardEvent<SVGSVGElement>) {
    const current = getViewport()
    const point = { x: (canvasWidth / 2 - current.x) / current.zoom, y: (canvasHeight / 2 - current.y) / current.zoom }
    const step = 52 / current.zoom
    switch (event.key) {
      case "ArrowLeft": point.x -= step; break
      case "ArrowRight": point.x += step; break
      case "ArrowUp": point.y -= step; break
      case "ArrowDown": point.y += step; break
      case "+":
      case "=": center(point, current.zoom * 1.2); break
      case "-": center(point, current.zoom / 1.2); break
      case "Home": void fitView(fitOptions); break
      default: return
    }
    event.preventDefault()
    event.stopPropagation()
    if (event.key.startsWith("Arrow")) center(point)
  }

  const { left, top, right, bottom } = scene
  const caption = selected && scene.lookup.has(selected) ? selected : undefined
  const scale = Math.min(svgWidth / (right - left), height / (bottom - top))
  const mapId = id + "-map"
  const visibilityLabel = collapsed ? "Expand minimap" : "Collapse minimap"
  const sizeLabel = enlarged ? "Restore compact minimap" : "Enlarge minimap"
  return <Panel position="bottom-right" style={{ width: collapsed ? 148 : width }} className="react-flow__minimap trace-minimap nopan nowheel">
    <div className="trace-minimap-header">
      <div className="trace-minimap-caption" title={collapsed ? undefined : caption}>{collapsed ? "Minimap" : caption ?? "Graph overview"}</div>
      {!collapsed && <button type="button" className="trace-minimap-button" aria-label={sizeLabel} title={sizeLabel}
        aria-controls={mapId} onClick={toggleSize}>
        {enlarged ? <Minimize2 size={14} aria-hidden="true"/> : <Maximize2 size={14} aria-hidden="true"/>}
      </button>}
      <button type="button" className="trace-minimap-button" aria-label={visibilityLabel} title={visibilityLabel}
        aria-controls={mapId} aria-expanded={!collapsed} onClick={toggleVisibility}>
        {collapsed ? <ChevronUp size={15} aria-hidden="true"/> : <ChevronDown size={15} aria-hidden="true"/>}
      </button>
    </div>
    <svg id={mapId} ref={svgRef} role="img" aria-label="Graph overview" aria-describedby={id + "-help"} tabIndex={collapsed ? -1 : 0}
      style={collapsed ? { display: "none" } : undefined}
      width="100%" height={height} viewBox={[left, top, right - left, bottom - top].join(" ")}
      onPointerDown={begin} onPointerMove={move} onPointerUp={finish}
      onPointerCancel={finish} onLostPointerCapture={finish} onKeyDown={navigate}>
      <desc id={id + "-help"}>Click or drag to move the viewport. Use arrow keys to pan, plus or minus to zoom, and Home to fit the graph.</desc>
      {!collapsed && <>
        <Scene nodes={nodes} paths={paths} scale={scale} markerId={id + "-arrow"}/>
        <ViewportOutline left={left} top={top} right={right} bottom={bottom} scale={scale}
          canvasWidth={canvasWidth} canvasHeight={canvasHeight}/>
      </>}
    </svg>
  </Panel>
}
