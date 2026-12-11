import type { Graph, LogRecord } from "./types"
import { CodeLink, Flag, utc } from "./ui"

function matchingFrame(graph: Graph, path: string) {
  return graph.nodes.find(node => node.path === path || path.endsWith("/" + node.path))
}

export function LogRow({ row, graph }: { row: LogRecord; graph: Graph }) {
  return <details className="log-row">
    <summary><Flag tone={row.severity === "ERROR" || row.severity === "CRITICAL" ? "red" : row.severity === "WARNING" ? "orange" : "cyan"}>
      {row.severity}</Flag><span>{row.message || "Structured event"}</span><time>{utc(row.timestamp)}</time></summary>
    <div className="log-detail"><div className="key">
      <span>Record {row.id.slice(0, 8)}</span><span>Line {row.line}</span>{row.exception && <span>{row.exception}</span>}
      {row.request_id && <span>Request {row.request_id}</span>}{row.service && <span>Service {row.service}</span>}
      {row.status_code && <span>HTTP {row.status_code}</span>}{row.method && <span>{row.method} {row.route}</span>}
      {row.timezone_assumed && <span>Timezone assumed UTC</span>}
    </div>{row.frames.map((frame, index) => {
      const node = matchingFrame(graph, frame.path)
      return <div className="frame" key={index}><code>{frame.function || "frame"}</code>{node ? <CodeLink path={node.path} line={frame.line}/> : <span>{frame.path}:{frame.line}</span>}</div>
    })}</div>
  </details>
}
