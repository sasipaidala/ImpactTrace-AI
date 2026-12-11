import assert from "node:assert/strict"
import test from "node:test"
import { datedCounts, valueRows } from "../src/analytics.ts"

test("UTC counts keep different dates separate and exclude unknown times", () => {
  const counts = datedCounts([
    "2026-12-11T09:04:01Z",
    "2026-12-10T14:34:01+05:30",
    "2026-12-10T09:04:03Z",
    "2026-12-10T09:04:04",
    null,
  ], "minute")
  assert.deepEqual(counts, {
    rows: [
      { label: "2026-12-10 09:04", value: 2 },
      { label: "2026-12-11 09:04", value: 1 },
    ],
    untimed: 2,
  })
})

test("measurement rows preserve recorded zero and omit unavailable values", () => {
  assert.deepEqual(valueRows({ Direct: 0, Indirect: undefined, Unavailable: NaN }), [
    { label: "Direct", value: 0 },
  ])
})
