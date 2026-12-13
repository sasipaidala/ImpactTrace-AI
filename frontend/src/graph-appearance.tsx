import type { CSSProperties } from "react"
import type { Node as FlowNode } from "@xyflow/react"

export const kinds: Record<string, string> = {
  module: "var(--node-module)",
  api: "var(--node-api)",
  function: "var(--node-function)",
  method: "var(--node-method)",
  class: "var(--node-class)",
  model: "var(--node-model)",
}

export type TraceNode = FlowNode<{ name: string; kind: string; emphasized?: boolean }>

export const TRACE_NODE_RADIUS = 10
export const TRACE_HANDLE_SIZE = 7
export const TRACE_EDGE_ROUTE = { borderRadius: 5, offset: 20, stepPosition: .5 }
export const TRACE_MIN_ZOOM = .1
export const TRACE_MAX_ZOOM = 3

export function nodeAppearance(kind: string, emphasized: boolean) {
  const tone = kinds[kind] || kinds.module
  return { tone, border: emphasized ? tone : "var(--trace-node-outline)", highlight: "color-mix(in srgb, " + tone + " 38%, transparent)" }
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
