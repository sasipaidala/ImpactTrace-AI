import assert from "node:assert/strict"
import test from "node:test"
import { bounds, moduleGraph, place } from "../src/graph-model.ts"

const component = (id, module = id, kind = "module") => ({ id, module, kind, label: id, line: 1, end: 1, path: id + ".py" })
const edge = (source, target) => ({ source, target, kind: "calls", path: "", line: 1, certainty: "static" })

test("collapse symbol edges to distinct module links", () => {
  const nodes = [component("a"), component("b"), component("a.work", "a", "function"), component("b.work", "b", "function")]
  const graph = moduleGraph(nodes, [edge("a.work", "b.work"), edge("a.work", "b.work"), edge("a.work", "a")])
  assert.deepEqual(graph.nodes.map(item => item.id), ["a", "b"])
  assert.deepEqual(graph.edges.map(item => [item.source, item.target]), [["a", "b"]])
})

test("layout accepts cycles and isolated components", () => {
  const nodes = ["a", "b", "c", "d"].map(id => component(id))
  const positions = place(nodes, [edge("a", "b"), edge("b", "c"), edge("c", "b")], "hierarchy")
  assert.equal(positions.length, 4)
  assert.equal(new Set(positions.map(({x, y}) => [x, y].join(","))).size, 4)
  assert.ok(bounds(positions).width > 490)
})

test("empty input and compact grid have bounded positions", () => {
  assert.deepEqual(bounds([]), { width: 490, height: 215 })
  const positions = place(Array.from({length: 40}, (_, id) => component(String(id))), [], "grid")
  assert.equal(positions.length, 40)
  assert.equal(positions[0].x, positions[4].x)
  assert.ok(positions[4].y > positions[0].y)
})
