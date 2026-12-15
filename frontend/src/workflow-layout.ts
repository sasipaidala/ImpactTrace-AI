import type { Edge, Node } from "./types.ts"

export type DiagramView = "workflow" | "system" | "sequence" | "data" | "database" | "calls"
export function workflowRole(node: Node, edges: Edge[]) {
  if (node.kind === "decision" || node.kind === "model" || node.kind === "api") return node.kind
  if (edges.some(edge => edge.source === node.id && edge.kind === "request") || node.kind === "component") return "frontend"
  if (edges.some(edge => edge.target === node.id && edge.kind === "service")) return "service"
  if (node.language === "JSX" || node.language === "TSX") return "frontend"
  return node.kind === "module" ? "module" : "backend"
}

export function workflowLayout(nodes: Node[], edges: Edge[], view: DiagramView, vertical: boolean, grid: boolean, spacing: number) {
  const lookup = new Set(nodes.map(node => node.id))
  const roleById = new Map(nodes.map(node => [node.id, workflowRole(node, edges)]))
  const next = new Map<string, Set<string>>()
  const incoming = new Set<string>()
  for (const edge of edges) {
    if (!lookup.has(edge.source) || !lookup.has(edge.target) || edge.source === edge.target) continue
    if (!next.has(edge.source)) next.set(edge.source, new Set())
    next.get(edge.source)?.add(edge.target)
    incoming.add(edge.target)
  }
  const depth = new Map<string, number>()
  const queue = nodes.filter(node => !incoming.has(node.id)).map(node => node.id)
  for (const key of [...queue, ...lookup]) {
    if (depth.has(key)) continue
    depth.set(key, 0)
    const group = [key]
    for (const current of group) for (const target of next.get(current) ?? []) {
      if (depth.has(target)) continue
      depth.set(target, (depth.get(current) ?? 0) + 1)
      group.push(target)
    }
  }
  const slots = new Map<number, number>()
  const roles = ["frontend", "api", "backend", "service", "model", "module", "decision"]
  const rankCounts = new Map<number, number>()
  const roleCounts = new Map<string, number>()
  for (const node of nodes) {
    const rank = depth.get(node.id) ?? 0
    const role = roleById.get(node.id) ?? "module"
    rankCounts.set(rank, (rankCounts.get(rank) ?? 0) + 1)
    roleCounts.set(role, (roleCounts.get(role) ?? 0) + 1)
  }
  const laneDepth = Math.max(1, ...rankCounts.values())
  const columnCount = view === "workflow" || view === "sequence" ? 3 : 4
  return nodes.map((node, index) => {
    const role = roleById.get(node.id) ?? "module"
    const rank = view === "system" ? roles.indexOf(role) : depth.get(node.id) ?? 0
    const slot = slots.get(rank) ?? 0
    slots.set(rank, slot + 1)
    const width = role === "decision" ? 110 : Math.min(218, Math.max(144, 108 + Math.min(node.label.length, 42) * 3))
    const height = role === "decision" ? 82 : 70
    let x: number, y: number
    if (grid || (nodes.length > 15 && view !== "system")) {
      x = index % columnCount * 260
      y = Math.floor(index / columnCount) * 125
    } else if (view === "system") {
      const activeRoles = roles.filter(roleName => roleCounts.has(roleName))
      x = (slot % columnCount) * 260
      const before = activeRoles.slice(0, activeRoles.indexOf(role)).reduce((sum, key) =>
        sum + Math.ceil((roleCounts.get(key) ?? 0) / columnCount), 0)
      y = (before + Math.floor(slot / columnCount)) * 123
    } else {
      const within = rank % columnCount
      const band = Math.floor(rank / columnCount)
      const column = band % 2 ? columnCount - within - 1 : within
      x = vertical ? (band * laneDepth + slot) * 250 : column * 270
      y = vertical ? column * 128 : (band * laneDepth + slot) * 115
    }
    return { node, role, x: x * spacing, y: y * spacing, width, height }
  })
}
