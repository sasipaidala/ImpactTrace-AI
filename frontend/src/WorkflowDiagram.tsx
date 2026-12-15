import { useEffect, useMemo, useRef, useState } from "react"
import {
  ReactFlow, Background, BackgroundVariant, Controls, Handle, MarkerType, MiniMap, Position,
  type Edge as FlowEdge, type Node as FlowNode, type NodeProps, type ReactFlowInstance,
} from "@xyflow/react"
import { Box, Braces, Database, GitBranch, Layers, Monitor, Route, Server } from "lucide-react"
import "@xyflow/react/style.css"
import type { Edge, Node } from "./types"
import { workflowLayout, type DiagramView } from "./workflow-layout"

const roleIcons = { module: Layers, api: Route, frontend: Monitor, service: Braces, backend: Server, model: Database, decision: GitBranch }
const typeNames: Record<string, string> = { model: "Database", frontend: "Frontend", api: "API", service: "Service",
  backend: "Backend", decision: "Decision", module: "Module" }
const edgeNames: Record<string, string> = { request: "HTTP request", handles: "Dispatch", calls: "Calls",
  service: "Service call", database: "Data operation", "foreign key": "Foreign key", condition: "Tests condition",
  event: "Event binding", import: "Imports" }
type Card = FlowNode<{ title: string; role: string; detail?: string }, "workflowCard">
function ComponentCard({ data }: NodeProps<Card>) {
  const Icon = roleIcons[data.role as keyof typeof roleIcons] ?? Box
  return <div className={"workflow-node node-" + data.role} title={data.title}>
    <Handle id="left-in" type="target" position={Position.Left} isConnectable={false}/>
    <Handle id="right-in" type="target" position={Position.Right} isConnectable={false}/>
    <Handle id="top-in" type="target" position={Position.Top} isConnectable={false}/>
    <Handle id="left-out" type="source" position={Position.Left} isConnectable={false}/>
    <Handle id="right-out" type="source" position={Position.Right} isConnectable={false}/>
    <Handle id="bottom-out" type="source" position={Position.Bottom} isConnectable={false}/>
    <div className="workflow-node-label"><Icon size={15}/><small>{typeNames[data.role] ?? "Component"}</small></div>
    <strong>{data.title}</strong>
    {data.detail && <span>{data.detail}</span>}
  </div>
}
const nodeTypes = { workflowCard: ComponentCard }

export default function WorkflowDiagram({ nodes, edges, view, direction, layout, spacing, selected, highlighted, onSelect }:
  { nodes: Node[]; edges: Edge[]; view: DiagramView; direction: "horizontal" | "vertical";
    layout: "grid" | "hierarchy"; spacing: number; selected?: string; highlighted: Set<string>; onSelect: (node: Node) => void }) {
  const [map, setMap] = useState(false)
  const [instance, setInstance] = useState<ReactFlowInstance<Card, FlowEdge> | null>(null)
  const wrapper = useRef<HTMLDivElement>(null)
  const arranged = useMemo(() => workflowLayout(nodes, edges, view, direction === "vertical", layout === "grid", spacing),
    [nodes, edges, view, direction, layout, spacing])
  const byId = new Map(arranged.map(item => [item.node.id, item]))
  const cards: Card[] = arranged.map(item => ({
    id: item.node.id, type: "workflowCard", position: { x: item.x, y: item.y },
    width: item.width, height: item.height, selected: selected === item.node.id,
    ariaLabel: item.node.id, ariaRole: "button", draggable: false, deletable: false,
    domAttributes: { "aria-pressed": selected === item.node.id },
    className: highlighted.has(item.node.id) ? "workflow-node-visited" : undefined,
    data: { title: item.node.label, role: item.role, detail: item.node.language },
  }))
  const links: FlowEdge[] = edges.flatMap((edge, i) => {
    const from = byId.get(edge.source), to = byId.get(edge.target)
    if (!from || !to) return []
    const vertical = to.y > from.y + 85 && Math.abs(to.x - from.x) < 150
    const left = to.x < from.x
    const active = edge.source === selected || edge.target === selected
      || highlighted.has(edge.source) && highlighted.has(edge.target)
    const color = active ? "var(--graph-active)" : "var(--graph-edge)"
    return [{ id: String(i), source: edge.source, target: edge.target, type: "smoothstep",
      sourceHandle: vertical ? "bottom-out" : left ? "left-out" : "right-out",
      targetHandle: vertical ? "top-in" : left ? "right-in" : "left-in",
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 15, height: 15 },
      label: active || edges.length < 9 ? edgeNames[edge.kind] : undefined,
      labelStyle: { fill: "var(--text)", fontSize: 12, fontWeight: 600 },
      labelBgStyle: { fill: "var(--surface)", fillOpacity: 0.94 },
      style: { stroke: color, strokeWidth: active ? 2.6 : 1.4, strokeDasharray: edge.certainty === "static" ? undefined : "6 4" },
    }]
  })
  const geometry = JSON.stringify(arranged.map(({ node, x, y, width, height }) => [node.id, x, y, width, height]))
  useEffect(() => {
    if (!instance || !wrapper.current || geometry === "[]") return
    let frame = 0
    const fit = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => { void instance.fitView({ padding: 0.14, maxZoom: 1.32 }) })
    }
    const observer = new ResizeObserver(fit)
    observer.observe(wrapper.current)
    fit()
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [instance, geometry])
  if (!arranged.length) return null
  return <div className={"workflow-diagram view-" + view} ref={wrapper} role="group" aria-label="Interactive dependency graph">
    <ReactFlow<Card, FlowEdge> nodes={cards} edges={links} nodeTypes={nodeTypes} onInit={setInstance}
      onNodeClick={(_, node) => { const item = byId.get(node.id); if (item) onSelect(item.node) }}
      onNodesChange={changes => {
        for (const change of changes) {
          if (change.type !== "select" || !change.selected || selected === change.id) continue
          const item = byId.get(change.id)
          if (item) onSelect(item.node)
        }
      }}
      fitView fitViewOptions={{ padding: 0.14, maxZoom: 1.32 }} minZoom={0.14} maxZoom={2.5}
      nodesDraggable={false} nodesConnectable={false} edgesFocusable={false} deleteKeyCode={null}
      zoomOnScroll={false} panOnDrag multiSelectionKeyCode={null}>
      <Background variant={BackgroundVariant.Dots} gap={24} size={1}/>
      <Controls showInteractive={false} fitViewOptions={{ padding: 0.14, maxZoom: 1.32 }}/>
      {map && <MiniMap pannable zoomable position="bottom-right" style={{ width: 146, height: 78 }}
        nodeColor={node => node.selected ? "var(--graph-active)" : "var(--trace-node-outline)"}
        maskColor="var(--minimap-bg)" maskStrokeColor="var(--graph-active)" maskStrokeWidth={1}/>}
    </ReactFlow>
    <button type="button" className="button small workflow-map-toggle" aria-expanded={map}
      onClick={() => setMap(open => !open)}>{map ? "Hide minimap" : "Show minimap"}</button>
  </div>
}
