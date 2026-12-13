export type ChartRow = { label: string; time?: number; [key: string]: string | number | undefined }
export type ChartSeries = { key: string; label: string; color: string }
export type ChartView = "donut" | "bars" | "columns" | "line" | "timeline"

export const palette = ["chart-primary", "chart-secondary", "chart-tertiary", "chart-quaternary", "chart-fifth", "chart-sixth"]
export const defaultSeries = [{ key: "value", label: "Count", color: "chart-primary" }]
export const timelineSeries = [
  { key: "deployment", label: "Supplied deployment", color: "chart-secondary" },
  { key: "observed", label: "Observed log event", color: "chart-fifth" },
]

export function valueRows(values: Record<string, number>): ChartRow[] {
  return Object.entries(values)
    .filter(([, value]) => Number.isFinite(value))
    .map(([label, value]) => ({ label, value }))
}

export function countRows(labels: Iterable<string>): ChartRow[] {
  const counts = new Map<string, number>()
  for (const label of labels) counts.set(label, (counts.get(label) ?? 0) + 1)
  return Array.from(counts, ([label, value]) => ({ label, value }))
}

export function timestamp(value: string | null): number | undefined {
  const time = value && /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? Date.parse(value) : NaN
  return Number.isFinite(time) ? time : undefined
}

export function utcLabel(time: number) {
  return new Date(time).toISOString().replace("T", " ").replace("Z", " UTC")
}

export function datedCounts(values: (string | null)[], bucket: "day" | "minute") {
  const labels = values.flatMap(value => {
    const time = timestamp(value)
    if (time === undefined) return []
    const iso = new Date(time).toISOString()
    return [bucket === "day" ? iso.slice(0, 10) : iso.slice(0, 16).replace("T", " ")]
  })
  return {
    rows: countRows(labels.sort()),
    untimed: values.length - labels.length,
  }
}
