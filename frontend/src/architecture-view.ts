import type { Graph, Edge } from "./types"
import type { Layout } from "./graph-model"
import type { Viewport } from "@xyflow/react"

export type Scope = "modules" | "symbols" | "apis"
export type View = {
  scope: Scope; layout: Layout; search: string; kind: string; edgeType: string; selected: string
  expanded: boolean; minimapCollapsed: boolean; minimapEnlarged: boolean; chunk: number
  camera?: { key: string; viewport: Viewport }
}
export type GraphMemory = Map<string, View>

export function initialView(query: URLSearchParams, memory: GraphMemory, snapshot: string): View {
  const saved = memory.get(snapshot)
  if (saved && !["scope","node","path","layout","search","kind","relationship"].some(k => query.has(k))) return saved
  const mode = query.get("scope")
  const scope = mode === "modules" || mode === "symbols" || mode === "apis" ? mode : query.has("node") ? "symbols" : "modules"
  return {
    scope, selected: query.get("node") ?? "", search: query.get("search") ?? query.get("path") ?? "",
    layout: query.get("layout") === "grid" ? "grid" : "hierarchy",
    kind: scope === "symbols" ? query.get("kind") || "all" : "all",
    edgeType: query.get("relationship") || "all", expanded: false, chunk: 0,
    minimapCollapsed: saved?.minimapCollapsed ?? false, minimapEnlarged: saved?.minimapEnlarged ?? false,
  }
}

// Include connected handlers in the endpoint view. Never connect two endpoints by proximity.
export function apiModel(graph: Graph) {
  const endpoints = new Set(graph.nodes.filter(n => n.kind === "api").map(n => n.id))
  const visible = new Set(endpoints)
  const edges = graph.edges.filter(edge => endpoints.has(edge.source) || endpoints.has(edge.target))
  for (const edge of edges) { visible.add(edge.source); visible.add(edge.target) }
  return { nodes: graph.nodes.filter(n => visible.has(n.id)), edges }
}

// Follow two actual directed edges. Keep one example per indirect destination.
export function twoHops(id: string, edges: Edge[]) {
  const direct = new Map<string, Edge>()
  const paths = new Map<string, [Edge, Edge]>()
  for (const edge of edges) if (edge.source === id) direct.set(edge.target, edge)
  for (const edge of edges) {
    const first = direct.get(edge.source)
    if (first && edge.target !== id && !direct.has(edge.target) && !paths.has(edge.target)) {
      paths.set(edge.target, [first, edge])
      if (paths.size === 20) break
    }
  }
  return [...paths.values()]
}
