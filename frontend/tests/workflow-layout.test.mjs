import assert from "node:assert/strict"
import test from "node:test"
import { workflowLayout } from "../src/workflow-layout.ts"

test("workflow layout remains deterministic and separates variable cards through cycles and long sequences", () => {
  const nodes = Array.from({ length: 13 }, (_, i) => ({
    id: "N" + i, label: i % 2 ? "a fairly long route name for the diagram" : "short",
    kind: i === 4 ? "decision" : i % 3 ? "function" : "api",
  }))
  const edges = [...nodes.slice(1).map((node, index) => ({
    source: nodes[index].id, target: node.id, kind: index === 0 ? "request" : "calls",
  })), { source: "N12", target: "N4", kind: "calls" }]
  for (const mode of ["workflow", "system", "database"]) for (const vertical of [true, false]) {
    const result = workflowLayout(nodes, edges, mode, vertical, false, 1)
    assert.deepEqual(result, workflowLayout(nodes, edges, mode, vertical, false, 1))
    for (const [i, card] of result.entries()) for (const other of result.slice(i + 1)) {
      assert.ok(card.x + card.width <= other.x || other.x + other.width <= card.x ||
        card.y + card.height <= other.y || other.y + other.height <= card.y)
    }
  }
})
