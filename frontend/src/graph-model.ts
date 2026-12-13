import type { Edge, Node } from "./types.ts"

export type Layout = "hierarchy" | "grid"
export type Positioned = Node & { x: number; y: number }
export const NODE_W = 164
export const NODE_H = 62

export function moduleGraph(nodes: Node[], edges: Edge[]) {
  const ids = new Map(nodes.map(node => [node.id, node.module]))
  const modules = nodes.filter(node => node.kind === "module")
  const known = new Set(modules.map(node => node.id))
  const seen = new Set<string>()
  const connections = edges.flatMap(edge => {
    const source = ids.get(edge.source)
    const target = ids.get(edge.target)
    if (!source || !target || !known.has(source) || !known.has(target) || source === target) return []
    const key = [source, target, edge.kind].join("|")
    if (seen.has(key)) return []
    seen.add(key)
    return [{ ...edge, source, target }]
  })
  return { nodes: modules, edges: connections }
}

export function place(nodes: Node[], edges: Edge[], layout: Layout): Positioned[] {
  if (layout === "grid" || nodes.length > 100) {
    return nodes.map((node, index) => ({ ...node, x: 24 + index % 4 * 206, y: 25 + Math.floor(index / 4) * 98 }))
  }
  const lookup = new Map(nodes.map(node => [node.id, node]))
  const next = new Map<string, Set<string>>()
  const incoming = new Set<string>()
  for (const edge of edges) {
    if (!lookup.has(edge.source) || !lookup.has(edge.target) || edge.source === edge.target) continue
    const children = next.get(edge.source) ?? new Set<string>()
    children.add(edge.target)
    next.set(edge.source, children)
    incoming.add(edge.target)
  }
  const positions = new Map<string, number>()
  const queue = nodes.filter(node => !incoming.has(node.id) && next.has(node.id)).map(node => ({ id: node.id, depth: 0 }))
  const queued = new Set(queue.map(node => node.id))
  for (const node of queue) {
    positions.set(node.id, node.depth)
    for (const id of next.get(node.id) ?? []) {
      if (queued.has(id)) continue
      queued.add(id)
      queue.push({ id, depth: Math.min(node.depth + 1, 3) })
    }
  }
  for (const node of nodes) if (!positions.has(node.id)) positions.set(node.id, 0)
  const columns = new Map<number, Node[]>()
  for (const [id, column] of positions) {
    const node = lookup.get(id)
    if (!node) continue
    const items = columns.get(column)
    if (items) items.push(node)
    else columns.set(column, [node])
  }
  const rows = Math.max(1, ...[...columns.values()].map(items => items.length))
  return [...columns].flatMap(([column, items]) => items.map((node, row) => ({
    ...node, x: 24 + column * 210, y: 24 + (rows - items.length) * 45 + row * 90,
  })))
}

export function bounds(nodes: Positioned[]) {
  return {
    width: Math.max(490, ...nodes.map(node => node.x + NODE_W + 24)),
    height: Math.max(215, ...nodes.map(node => node.y + NODE_H + 24)),
  }
}
