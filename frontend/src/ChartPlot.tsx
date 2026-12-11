import { memo, useMemo } from "react"
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from "recharts"
import { palette, utcLabel, type ChartRow, type ChartSeries, type ChartView } from "./analytics"

const ticks = { fill: "var(--muted)", fontSize: 11 }
const lineColor = "var(--border)"
const tooltipStyle = {
  background: "var(--raised)", border: "1px solid var(--border)", borderRadius: 8, color: "var(--text)",
}
const tooltip = {
  contentStyle: tooltipStyle, labelStyle: { color: "var(--text)" }, itemStyle: { color: "var(--text)" },
  cursor: { fill: "var(--border-soft)", opacity: .6 }, isAnimationActive: false,
}
const margin = { top: 12, right: 16, bottom: 8, left: 4 }
const color = (tone: string) => "var(--" + tone + ")"
const shorten = (label: string) => label.length > 16 ? label.slice(0, 15) + "…" : label

function timeAxis(rows: ChartRow[]) {
  const times = [...new Set(rows.flatMap(row => row.time === undefined ? [] : [row.time]))]
  const first = times[0]
  const last = times.at(-1) ?? first
  const step = Math.ceil(times.length / 6)
  return {
    type: "number" as const,
    dataKey: "time",
    domain: ["dataMin", "dataMax"] as [string, string],
    ticks: times.filter((_, index) => index % step === 0 || index === times.length - 1),
    tickFormatter: (value: number) => {
      const iso = new Date(value).toISOString()
      return last - first < 60_000 ? iso.slice(11, 23) : iso.slice(5, 16).replace("T", " ")
    },
    tick: ticks,
    stroke: lineColor,
  }
}

const ChartPlot = memo(function ChartPlot({ title, view, rows, series }: {
  title: string; view: ChartView; rows: ChartRow[]; series: ChartSeries[]
}) {
  const axis = useMemo(() => view === "line" || view === "timeline" ? timeAxis(rows) : undefined, [view, rows])
  const lanes = useMemo(() => view === "timeline" ? series.map((item, lane) =>
    rows.filter(row => row[item.key] !== undefined).map(row => ({ ...row, lane }))) : [], [view, series, rows])
  if (view === "donut") return <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={32}>
    <PieChart title={title} accessibilityLayer>
      <Pie data={rows} dataKey="value" nameKey="label" innerRadius="53%" outerRadius="78%"
        stroke="var(--surface)" strokeWidth={2} isAnimationActive={false}>
        {rows.map((row, index) => <Cell key={row.label} fill={color(palette[index % palette.length])}/>)}
      </Pie>
      <Tooltip {...tooltip}/>
    </PieChart>
  </ResponsiveContainer>

  if (view === "timeline") return <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={32}>
    <ScatterChart title={title} accessibilityLayer margin={margin}>
      <CartesianGrid stroke={lineColor} vertical={false}/>
      <XAxis {...axis}/>
      <YAxis dataKey="lane" type="number" domain={[-.5, 1.5]} ticks={[0, 1]} tick={ticks} width={86}
        tickFormatter={value => value === 0 ? "Deployment" : "Observed log"} stroke={lineColor}/>
      <Tooltip isAnimationActive={false} content={({ active, payload }) => {
        const event = payload?.[0]?.payload
        return active && event ? <div role="status" className="analytics-tooltip">
          <strong>{event.label}</strong><span>{utcLabel(event.time)}</span>
        </div> : null
      }}/>
      {series.map((item, lane) => <Scatter key={item.key} name={item.label} fill={color(item.color)} isAnimationActive={false}
        data={lanes[lane]}/>)}
    </ScatterChart>
  </ResponsiveContainer>

  if (view === "line") return <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={32}>
    <LineChart title={title} accessibilityLayer data={rows} margin={margin}>
      <CartesianGrid stroke={lineColor} vertical={false}/>
      <XAxis {...axis}/>
      <YAxis domain={[0, 100]} allowDecimals={false} tick={ticks} stroke={lineColor} width={35}/>
      <Tooltip {...tooltip} labelFormatter={value => utcLabel(Number(value))}/>
      <Line dataKey="value" name={series[0].label} stroke={color(series[0].color)} strokeWidth={2} dot isAnimationActive={false}/>
    </LineChart>
  </ResponsiveContainer>

  const horizontal = view === "bars"
  return <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={32}>
    <BarChart title={title} accessibilityLayer data={rows} layout={horizontal ? "vertical" : "horizontal"} margin={margin}>
      <CartesianGrid stroke={lineColor} horizontal={!horizontal} vertical={horizontal}/>
      {horizontal ? <>
        <XAxis type="number" allowDecimals={false} tick={ticks} stroke={lineColor}/>
        <YAxis type="category" dataKey="label" interval={0} width={104} tickFormatter={shorten} tick={ticks} stroke={lineColor}/>
      </> : <>
        <XAxis dataKey="label" tick={ticks} minTickGap={16} stroke={lineColor}/>
        <YAxis allowDecimals={false} tick={ticks} stroke={lineColor} width={34}/>
      </>}
      <Tooltip {...tooltip}/>
      {series.map(item => <Bar key={item.key} dataKey={item.key} name={item.label} fill={color(item.color)}
        maxBarSize={28} radius={3} isAnimationActive={false}/>)}
    </BarChart>
  </ResponsiveContainer>
})

export default ChartPlot
