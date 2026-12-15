
import { memo, useCallback, useMemo, useState, useSyncExternalStore } from "react"
import * as m from "motion/react-m"

import {
  ReactFlow,
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  Position,
  Panel,
  useNodesState,
  type OnNodesChange,
  type Viewport,
  type Edge as FlowEdge,
  type NodeProps,
} from "@xyflow/react"

import "@xyflow/react/style.css"

import type { Edge, Node } from "./types"
import { GraphMiniMap, minimapSize, type MinimapControls } from "./GraphMiniMap"
import { nodeAppearance, TraceNodeContent, TRACE_EDGE_ROUTE, TRACE_MAX_ZOOM, TRACE_MIN_ZOOM, TRACE_NODE_RADIUS, type TraceNode } from "./graph-appearance"
import { useReducedWorkspaceMotion } from "./workspace-motion"
import {
  NODE_H,
  NODE_W,
  place,
  type Layout,
  type Positioned,
} from "./graph-model"

type GraphProps = {
  nodes: Node[]
  edges: Edge[]
  selected?: string
  onSelect: (node: Node) => void
  layout?: Layout
  compact?: boolean
  direction?: "horizontal" | "vertical"
  spacing?: number
  highlighted?: Set<string>
  initialViewport?: Viewport
  rememberViewport?: (value: Viewport) => void
  minimap?: MinimapControls
}

const compactFit = { padding: { top: 20, right: 32, bottom: 20, left: 46 } }
const narrowPreview = "(max-width: 768px)"

function subscribeNarrowPreview(update: () => void) {
  const query = matchMedia(narrowPreview)
  query.addEventListener("change", update)
  return () => query.removeEventListener("change", update)
}

function isNarrowPreview() {
  return matchMedia(narrowPreview).matches
}

const TraceNodeCard = memo(function TraceNodeCard({ id, data, selected }: NodeProps<TraceNode>) {
  const reduced = useReducedWorkspaceMotion()
  return <>
    {selected && <m.span className="trace-selection-feedback" aria-hidden="true"
      initial={reduced ? false : { opacity: 0 }} animate={{ opacity: 1 }}/>}
    <Handle type="target" position={Position.Left} id="left-in" isConnectable={false}/>
    <Handle type="source" position={Position.Left} id="left-out" isConnectable={false} className="trace-route-handle"/>
    <Handle type="target" position={Position.Right} id="right-in" isConnectable={false} className="trace-route-handle"/>
    <Handle type="source" position={Position.Right} id="right-out" isConnectable={false}/>
    <TraceNodeContent name={data.name} kind={data.kind} title={id}/>
  </>
})

const nodeTypes = { trace: TraceNodeCard }

function makeNodes(items: Positioned[]): TraceNode[] {
  return items.map((node) => ({
    id: node.id,
    type: "trace",
    position: { x: node.x, y: node.y },
    draggable: true,
    selectable: true,
    connectable: false,
    deletable: false,
    ariaLabel: node.id,
    ariaRole: "button",
    data: {
      name: node.label,
      kind: node.kind,
    },
  }))
}

function FlowCanvas({
  positioned,
  nodes,
  edges,
  selected,
  onSelect,
  compact = false,
  narrow,
  highlighted,
  minimap, initialViewport, rememberViewport,
}: GraphProps & { positioned: Positioned[]; narrow: boolean }) {
  const [camera] = useState(initialViewport)
  const initialNodes = useMemo(() => makeNodes(positioned), [positioned])
  const [localNodes, setLocalNodes, applyChanges] = useNodesState(initialNodes)
  const size = useMemo(() => minimapSize(narrow, minimap?.enlarged ?? false), [narrow, minimap?.enlarged])
  const fitOptions = useMemo(() => compact ? compactFit : {
    padding: { top: 56, right: 35, bottom: minimap?.collapsed ? 58 : size.height + 56, left: 30 },
  }, [compact, minimap?.collapsed, size.height])

  const lookup = useMemo(
    () => new Map(nodes.map((node) => [node.id, node])),
    [nodes],
  )
  const positions = useMemo(() => new Map(localNodes.map(node => [node.id, node.position])), [localNodes])

  const [nodeStyles] = useState(() => new WeakMap<TraceNode, TraceNode[]>())
  const displayNodes = useMemo(() => localNodes.map((item) => {
    const node = lookup.get(item.id)

    if (!node) return item

    const active = selected === node.id
    const emphasized = highlighted?.has(node.id) ?? false
    const variant = Number(active) + Number(emphasized) * 2
    const cached = nodeStyles.get(item) ?? []
    if (cached[variant]) return cached[variant]
    const { border, highlight } = nodeAppearance(node.kind, active || emphasized)

    const display: TraceNode = {
      ...item,
      selected: active,
      domAttributes: { "aria-pressed": active },
      data: { ...item.data, emphasized },
      style: {
        width: NODE_W,
        height: NODE_H,
        borderRadius: TRACE_NODE_RADIUS,
        border: `1px solid ${border}`,
        boxShadow: active || emphasized ? `0 0 0 2px ${highlight}` : "none",
      },
    }
    cached[variant] = display
    nodeStyles.set(item, cached)
    return display
  }), [localNodes, lookup, selected, highlighted, nodeStyles])

  const visibleEdges = useMemo(() => edges.filter(edge => lookup.has(edge.source) && lookup.has(edge.target)), [edges, lookup])
  const displayEdges: FlowEdge[] = useMemo(() => visibleEdges.map((edge, index) => {
      const active =
        edge.source === selected ||
        edge.target === selected ||
        Boolean(
          highlighted?.has(edge.source) &&
          highlighted?.has(edge.target),
        )

      const color = active ? "var(--graph-active)" : "var(--graph-edge)"
      const deltaX = positions.get(edge.target)!.x - positions.get(edge.source)!.x
      const sameColumn = Math.abs(deltaX) < NODE_W / 2

      return {
        id: JSON.stringify([
          edge.source,
          edge.target,
          edge.kind,
          index,
        ]),
        source: edge.source,
        target: edge.target,
        sourceHandle: !sameColumn && deltaX < 0 ? "left-out" : "right-out",
        targetHandle: sameColumn || deltaX < 0 ? "right-in" : "left-in",
        type: "smoothstep",
        pathOptions: TRACE_EDGE_ROUTE,
        selectable: false,
        deletable: false,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color,
        },
        style: {
          stroke: color,
          strokeWidth: active ? 2.2 : 1.2,
          strokeDasharray:
            edge.certainty === "inferred" ? "5 4" : undefined,
          opacity: active ? 1 : 0.94,
        },
      }
    }), [visibleEdges, positions, selected, highlighted])

  const selectNode = useCallback((id: string) => {
    const node = lookup.get(id)
    if (node) onSelect(node)
  }, [lookup, onSelect])

  const onNodesChange = useCallback<OnNodesChange<TraceNode>>(changes => {
    let geometryChanged = false
    for (const change of changes) {
      if (change.type !== "select") geometryChanged = true
      else if (change.selected && change.id !== selected) selectNode(change.id)
    }
    if (geometryChanged) applyChanges(changes)
  }, [applyChanges, selected, selectNode])

  function resetPositions() {
    const original = new Map(
      positioned.map((node) => [
        node.id,
        { x: node.x, y: node.y },
      ]),
    )

    setLocalNodes((current) =>
      current.map((node) => ({
        ...node,
        position: original.get(node.id) ?? node.position,
      })),
    )
  }

  return (
    <div
      className={`impact-flow ${compact ? "impact-flow-compact" : ""}`}
      aria-label="Interactive dependency graph"
      role="group"
    >
      <ReactFlow
        nodes={displayNodes}
        nodeTypes={nodeTypes}
        edges={displayEdges}
        onNodesChange={onNodesChange}
        fitView={!camera}
        defaultViewport={camera}
        onMoveEnd={rememberViewport && ((_, viewport) => rememberViewport(viewport))}
        fitViewOptions={fitOptions}
        minZoom={TRACE_MIN_ZOOM}
        maxZoom={TRACE_MAX_ZOOM}
        nodesDraggable
        nodesConnectable={false}
        edgesReconnectable={false}
        edgesFocusable={false}
        deleteKeyCode={null}
        multiSelectionKeyCode={null}
        selectionKeyCode={null}
        zoomOnScroll
        panOnDrag
      >
        <Background
          variant={BackgroundVariant.Dots}
          gap={20}
          size={1}
        />

        <Controls showInteractive={false} fitViewOptions={fitOptions} />

        {minimap && (
          <GraphMiniMap nodes={displayNodes} edges={displayEdges} selected={selected} size={size} controls={minimap} fitOptions={fitOptions}
            onSelect={selectNode}/>
        )}

        {!compact && (
          <Panel position="top-right">
            <button
              type="button"
              className="button small"
              onClick={resetPositions}
            >
              Reset layout
            </button>
          </Panel>
        )}
      </ReactFlow>
    </div>
  )
}

export const GraphView = memo(function GraphView(props: GraphProps) {
  const {
    nodes,
    edges,
    layout = "hierarchy",
    compact = false,
    direction = "horizontal",
    spacing = 1,
  } = props
  const narrow = useSyncExternalStore(subscribeNarrowPreview, isNarrowPreview)
  const [showAll, setShowAll] = useState(false)
  const previewLimit = narrow ? 8 : 12
  const visible = useMemo(() => {
    if (!compact || showAll || nodes.length <= previewLimit) return nodes
    const focus = nodes.find(node => node.id === props.selected)
    const preview = nodes.slice(0, previewLimit)
    return focus && !preview.includes(focus) ? [...preview.slice(0, -1), focus] : preview
  }, [nodes, compact, showAll, previewLimit, props.selected])

  const positioned = useMemo(() => {
    const arranged = place(visible, edges, layout).map(node => ({
      ...node,
      x: (direction === "vertical" ? node.y * 2 : node.x) * spacing,
      y: (direction === "vertical" ? node.x / 2 : node.y) * spacing,
    }))
    return compact && narrow ? arranged.map((node, index) => ({
      ...node, x: 24 + index % 2 * 204, y: 24 + Math.floor(index / 2) * 82,
    })) : arranged
  }, [visible, edges, layout, compact, narrow, direction, spacing])

  const layoutKey = useMemo(() => JSON.stringify([
    layout,
    positioned.map((node) => [
      node.id,
      node.x,
      node.y,
    ]),
  ]), [layout, positioned])

  if (!positioned.length) {
    return (
      <div className="impact-flow-empty">
        No components available to display.
      </div>
    )
  }

  return (
    <>
      <FlowCanvas key={layoutKey} {...props} nodes={visible} positioned={positioned} narrow={narrow}/>
      {compact && nodes.length > previewLimit && <div className="graph-caption row wrap between">
        <span>Showing {visible.length} of {nodes.length} components</span>
        <button type="button" className="button small" aria-pressed={showAll}
          onClick={() => setShowAll(value => !value)}>{showAll ? "Show fewer" : "Show all components"}</button>
      </div>}
    </>
  )
})
