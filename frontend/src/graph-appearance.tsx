import type { CSSProperties } from "react"
import type { Node as FlowNode } from "@xyflow/react"

export const kinds: Record<string, string> = {
  module: "#51d7f0",
  api: "#56e5ae",
  function: "#ad9bff",
  method: "#c6a8ff",
  class: "#f6bd6a",
  model: "#f092b4",
}

export type TraceNode = FlowNode<{ name: string; kind: string; emphasized?: boolean }>

export const TRACE_NODE_RADIUS = 10
export const TRACE_HANDLE_SIZE = 7
export const TRACE_EDGE_ROUTE = { borderRadius: 5, offset: 20, stepPosition: .5 }
export const TRACE_MIN_ZOOM = .1
export const TRACE_MAX_ZOOM = 3

export function nodeAppearance(kind: string, emphasized: boolean) {
  const tone = kinds[kind] || kinds.module
  return { tone, border: emphasized ? tone : "var(--trace-node-outline)", highlight: `${tone}55` }
}

export function TraceNodeContent({ name, kind, title, style, showName = true, showType = true }: {
  name: string
  kind: string
  title?: string
  style?: CSSProperties
  showName?: boolean
  showType?: boolean
}) {
  return <div className="trace-node-content" title={title} style={style}>
    <span className="trace-node-indicator" style={{ background: nodeAppearance(kind, false).tone }}/>
    {showName && <div className="trace-node-details">
      <strong>{name}</strong>
      {showType && <small>{kind.toUpperCase()}</small>}
    </div>}
  </div>
}
