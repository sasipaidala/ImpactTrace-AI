import { memo } from "react"
import { ChartCard } from "./ChartCard"
import { countRows, datedCounts, timestamp, timelineSeries, valueRows } from "./analytics"
import type { Graph, Impact, Incident, Overview } from "./types"
import { Panel } from "./ui"

const points = [{ key: "value", label: "Points", color: "chart-secondary" }]
const dependencyCounts = [
  { key: "incoming", label: "Incoming", color: "chart-primary" },
  { key: "outgoing", label: "Outgoing", color: "chart-secondary" },
]

function complexityValues(graph: Graph) {
  return graph.nodes.flatMap(node => typeof node.complexity === "number" && Number.isFinite(node.complexity) ? [node.complexity] : [])
}

function ComplexityChart({ values }: { values: number[] }) {
  const bins = [
    { label: "0–2", value: values.filter(value => value <= 2).length },
    { label: "3–5", value: values.filter(value => value > 2 && value <= 5).length },
    { label: "6+", value: values.filter(value => value > 5).length },
  ]
  return <ChartCard title="Function complexity" caption="Functions and methods with recorded AST complexity."
    rows={values.length ? bins : []} view="columns" empty="Complexity measurements are unavailable for this revision."/>
}

function ArchitectureIndicators({ graph, depth }: { graph: Graph; depth: number }) {
  const complexity = complexityValues(graph)
  return <Panel title="Architecture indicators" caption="Static module relationships in the recorded graph">
    <div className="indicator-row">
      <div><b>{depth}</b><span>Dependency depth</span></div>
      <div><b>{graph.metrics.cycles.length}</b><span>Circular paths</span></div>
      <div><b>{graph.metrics.clusters.length}</b><span>Cyclic clusters</span></div>
      <div><b>{graph.metrics.isolated.length}</b><span>Isolated modules</span></div>
      <div><b>{complexity.length ? Math.max(...complexity) : "Unavailable"}</b><span>Peak function complexity</span></div>
    </div>
  </Panel>
}

export const OverviewAnalytics = memo(function OverviewAnalytics({ stats, graph }: { stats: Overview; graph: Graph | null }) {
  const activity = datedCounts(stats.activity.map(item => item.created), "day")
  return <>
    <div className="chart-grid">
      <ChartCard title="Component composition" view="donut" rows={valueRows(stats.kinds)} empty="No analyzed components in this scope."/>
      <ChartCard title="Change risk" view="donut" rows={valueRows(stats.risk)} empty="No saved change analyses in this scope."/>
      <ChartCard title="Incident severity" view="donut" rows={valueRows(stats.severity)} empty="No recorded incident groups in this scope."/>
      {graph && <ChartCard title="Dependency types" rows={countRows(graph.edges.map(edge => edge.kind))}
        caption="Relationships in the selected revision." empty="No resolved dependencies in this revision."/>}
      {graph && <ComplexityChart values={complexityValues(graph)}/>}
      <ChartCard title="Recent activity by UTC day" view="columns" rows={activity.rows}
        caption={`Up to 15 recent events. Scans cover the workspace. Analyses and incidents follow the current scope.${activity.untimed ? ` Undated events excluded (${activity.untimed}).` : ""}`}
        empty="No timestamped activity is available."/>
    </div>
    {graph && <ArchitectureIndicators graph={graph} depth={stats.depth}/>}
  </>
})

export const RepoMindAnalytics = memo(function RepoMindAnalytics({ graph }: { graph: Graph }) {
  const connections = new Map(graph.nodes.map(node => [node.id, { label: node.id, incoming: 0, outgoing: 0 }]))
  for (const edge of graph.edges) {
    const source = connections.get(edge.source)
    const target = connections.get(edge.target)
    if (source && target) {
      source.outgoing += 1
      target.incoming += 1
    }
  }
  const ranked = [...connections.values()].filter(row => row.incoming + row.outgoing > 0)
    .sort((a, b) => (b.incoming + b.outgoing) - (a.incoming + a.outgoing) || a.label.localeCompare(b.label))
  return <>
    <div className="chart-grid">
      <ChartCard title="Components by type" view="donut" rows={countRows(graph.nodes.map(node => node.kind))}
        caption="Recorded components across the selected revision."/>
      <ChartCard title="Most connected components" rows={ranked.slice(0, 8)} series={dependencyCounts}
        caption="Up to eight components ranked by total incoming and outgoing recorded relationships."
        empty="No resolved component connections in this revision."/>
      <ComplexityChart values={complexityValues(graph)}/>
    </div>
    <ArchitectureIndicators graph={graph} depth={graph.metrics.depth}/>
  </>
})

export const ImpactAnalytics = memo(function ImpactAnalytics({ result }: { result: Impact["result"] }) {
  const depths = countRows(result.affected.map(node => node.distance).filter(Number.isFinite)
    .sort((a, b) => a - b).map(depth => String(depth)))
  return <div className="chart-grid">
    <ChartCard title="Reach by dependency distance" view="donut"
      rows={valueRows({ Direct: result.direct, Indirect: result.indirect })} empty="No affected dependents in this analysis."/>
    <ChartCard title="Risk-score factors" series={points} rows={result.factors.filter(factor => Number.isFinite(factor.points))
      .map(factor => ({ label: factor.label, value: factor.points }))}
      caption="Recorded point contributions. The final risk score is capped at 100."/>
    <ChartCard title="Dependent component types" view="donut" rows={countRows(result.affected.map(node => node.kind))}
      caption="Dependent components reached by this analysis." empty="No affected dependents in this analysis."/>
    <ChartCard title="Propagation depth" view="columns" rows={depths}
      caption="Affected components by recorded link distance from the change."
      empty="No dependent distances are available for this analysis."/>
  </div>
})

export const RiskHistory = memo(function RiskHistory({ analyses }: { analyses: Impact[] }) {
  const series = analyses.flatMap(item => {
    const time = timestamp(item.created)
    const value = item.result.score
    return time !== undefined && Number.isFinite(value) ? [{ label: item.title, time, value }] : []
  }).sort((a, b) => a.time - b.time)
  const sufficient = new Set(series.map(row => row.time)).size >= 2
  return <ChartCard title="Saved risk scores over time" view="line" series={[{ ...points[0], label: "Risk score" }]}
    rows={sufficient ? series : []} caption="Up to 50 saved analyses of this revision, by creation time (UTC)."
    empty="At least two saved, distinctly timestamped analyses are needed to show a trend."/>
})

export const IncidentDistributions = memo(function IncidentDistributions({ incidents }: { incidents: Incident[] }) {
  return <div className="chart-grid">
    <ChartCard title="Incident groups by severity" view="donut"
      rows={countRows(incidents.map(item => item.severity).filter(Boolean))}
      caption="Incident groups on the current filtered page." empty="No severity records on this page."/>
    <ChartCard title="Incident groups by status" view="donut"
      rows={countRows(incidents.map(item => item.status).filter(Boolean))}
      caption="Incident groups on the current filtered page." empty="No status records on this page."/>
  </div>
})

export const IncidentEvidenceCharts = memo(function IncidentEvidenceCharts({ item }: { item: Incident }) {
  const sample = `Retained sample of ${item.records.length} of ${item.count} matching events.`
  const frequency = datedCounts(item.records.map(row => row.timestamp), "minute")
  const services = countRows(item.records.flatMap(row => row.service.trim() ? [row.service] : []))
    .sort((a, b) => Number(b.value) - Number(a.value) || a.label.localeCompare(b.label))
  const unassigned = item.records.filter(row => !row.service.trim()).length
  const observed = item.records.flatMap(row => {
    const time = timestamp(row.timestamp)
    return time === undefined ? [] : [{ label: "Observed log event", time, observed: 1 }]
  })
  const deployments = item.deployments.flatMap(event => {
    const time = timestamp(event.timestamp)
    return time === undefined ? [] : [{ label: "Supplied deployment · " + (event.label || "Deployment event"), time, deployment: 0 }]
  })
  const timeline = observed.length && deployments.length
    ? [...observed, ...deployments].sort((a, b) => a.time - b.time)
    : []
  return <div className="chart-grid">
    <ChartCard title="Error frequency" view="columns" rows={frequency.rows}
      caption={`Events per recorded UTC minute. ${sample}${frequency.untimed ? ` ${frequency.untimed} ${frequency.untimed === 1 ? "event has" : "events have"} no usable timestamp.` : ""}`}
      empty="No retained error events have usable timestamps."/>
    <ChartCard title="Errors by service" rows={services.slice(0, 8)}
      caption={`Top eight named services. ${sample}${unassigned ? ` ${unassigned} events have no supplied service.` : ""}`}
      empty="The retained events have no supplied service names."/>
    <ChartCard title="Deployment and incident correlation" view="timeline" rows={timeline} series={timelineSeries}
      caption={`Observed log timestamps and supplied deployment times (UTC). ${sample} Their timing provides correlation evidence only.`}
      empty="This timeline needs both a timestamped log event and a supplied deployment time."/>
  </div>
})
