"""Export a small public preview from the checked-in demo sources and logs."""

import json
from pathlib import Path

from app.demo import COMMIT, logs, sources
from app.engines.impacttrace import compute
from app.engines.incidentbrain import parse_logs
from app.engines.repomind import analyze


def main():
    graph = analyze(sources())
    incident = next(record for record in parse_logs(logs(), "checkout.log") if record["frames"])
    frame = incident["frames"][-1]
    trace = [next(node["id"] for node in graph["nodes"]
                  if node["label"] == entry["function"] and entry["path"].endswith(node["path"]))
             for entry in incident["frames"]]
    focus = trace[-1]
    visible = set(trace)
    visible.update(edge["target"] for edge in graph["edges"] if edge["source"] in trace)
    result = compute(graph, selection=focus)
    node_fields = ("id", "label", "kind", "path", "line", "end", "module")
    preview = {
        "revision": COMMIT[:8],
        "focus": focus,
        "nodes": [{key: node[key] for key in node_fields} for node in graph["nodes"] if node["id"] in visible],
        "edges": [edge for edge in graph["edges"] if {edge["source"], edge["target"]} <= visible],
        "impact": {"affected": len(result["affected"]), "visible": [focus] + [
            node["id"] for node in result["affected"] if node["id"] in visible]},
        "trace": {"visible": trace, "exception": incident["exception"],
                  "line": frame["line"], "path": next(node["path"] for node in graph["nodes"] if node["id"] == focus)},
    }
    target = Path(__file__).resolve().parents[2] / "frontend" / "src" / "landing-demo.json"
    target.write_text(json.dumps(preview, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
