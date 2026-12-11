import { lazy, memo, Suspense, useId } from "react"
import { defaultSeries, palette, utcLabel, type ChartRow, type ChartSeries, type ChartView } from "./analytics"
import { Disclosure, Loading, Panel } from "./ui"

const ChartPlot = lazy(() => import("./ChartPlot"))

export const ChartCard = memo(function ChartCard({ title, caption, rows, view = "bars", series = defaultSeries, empty = "No records in this scope." }: {
  title: string
  caption?: string
  rows: ChartRow[]
  view?: ChartView
  series?: ChartSeries[]
  empty?: string
}) {
  const captionId = useId()
  const hasValues = rows.some(row => series.some(({ key }) => typeof row[key] === "number"))
  // A zero-valued category can be listed even when there is no donut slice to draw.
  const canDraw = view !== "donut" || rows.some(row => typeof row.value === "number" && row.value > 0)
  return <Panel title={title} className="analytics-card">
    <figure className="analytics-figure" aria-label={title} aria-describedby={caption ? captionId : undefined}>
      {caption && <figcaption id={captionId}>{caption}</figcaption>}
      {hasValues && canDraw ? <div className={"analytics-plot analytics-" + view}
        style={view === "bars" ? { height: Math.max(190, 54 + rows.length * (series.length > 1 ? 38 : 25)) } : undefined}>
        <Suspense fallback={<Loading label={"Loading " + title.toLowerCase() + " chart"}/>}>
          <ChartPlot title={title} rows={rows} view={view} series={series}/>
        </Suspense>
      </div> : <p className="analytics-empty">{empty}</p>}
      {view === "donut" && hasValues && <ul className="analytics-legend" aria-label="Chart legend">
        {rows.map((row, index) => <li key={row.label}>
          <i aria-hidden="true" style={{ background: "var(--" + palette[index % palette.length] + ")" }}/>
          <span>{row.label}</span><strong>{row.value}</strong>
        </li>)}
      </ul>}
      {view !== "donut" && hasValues && <>
        {series.length > 1 && <ul className="analytics-legend" aria-label="Chart legend">
          {series.map(item => <li key={item.key}><i aria-hidden="true" style={{ background: "var(--" + item.color + ")" }}/>{item.label}</li>)}
        </ul>}
        <Disclosure className="analytics-data" title="Chart data" defer>
          <ChartTable title={title} rows={rows} view={view} series={series}/>
        </Disclosure>
      </>}
    </figure>
  </Panel>
})

function ChartTable({ title, rows, view, series }: { title: string; rows: ChartRow[]; view: ChartView; series: ChartSeries[] }) {
  return <div className="table-scroll"><table aria-label={title + " values"}>
    <thead><tr><th scope="col">{view === "timeline" ? "Event" : "Category"}</th>
      {rows.some(row => row.time !== undefined) && <th scope="col">Timestamp (UTC)</th>}
      {view !== "timeline" && series.map(item => <th scope="col" key={item.key}>{item.label}</th>)}</tr></thead>
    <tbody>{rows.map((row, index) => <tr key={index}>
      <th scope="row">{row.label}</th>
      {row.time !== undefined && <td>{utcLabel(row.time)}</td>}
      {view !== "timeline" && series.map(item => <td key={item.key}>{row[item.key] ?? "Unavailable"}</td>)}
    </tr>)}</tbody>
  </table></div>
}
