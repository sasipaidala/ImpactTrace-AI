import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime
from itertools import islice

from ..security.inputs import redact

ISO = re.compile(r"\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?")
LEVEL = re.compile(r"\b(CRITICAL|FATAL|ERROR|WARNING|WARN|INFO|DEBUG|TRACE)\b", re.I)
FRAME = re.compile(r'File "([^"]+)", line (\d+)(?:, in (.+))?')
EXCEPTION = re.compile(r"^\s*((?:[\w]+\.)*[\w]*(?:Error|Exception|Interrupt|Exit))\s*:\s*(.*)")
REQUEST = re.compile(r"(?i)\b(?:request[_ -]?id|trace[_ -]?id)[:= ]+([\w.-]+)")
HTTP = re.compile(r'"(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) ([^ ?"]+)[^"]*" (\d{3})')
MAX_RECORDS = 3000


def timestamp(value):
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00").replace(",", "."))
    except (OverflowError, ValueError):
        return None
    try:
        return moment.astimezone(UTC).isoformat() if moment.tzinfo else moment.replace(tzinfo=UTC).isoformat()
    except OverflowError:
        return None


def record_from(raw, number):
    row = {str(key).strip().lower(): value for key, value in raw.items()}
    message = str(row.get("message") or row.get("msg") or row.get("error") or "")
    severity = str(row.get("severity") or row.get("level") or "INFO").upper()
    level = {"WARN": "WARNING", "FATAL": "CRITICAL"}.get(severity, severity)
    if level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "TRACE"}:
        level = "INFO"
    raw_time = row.get("timestamp") or row.get("time") or row.get("asctime")
    parsed_time = timestamp(raw_time)
    status = str(row.get("status_code") or row.get("status") or "")
    result = {
        "line": number, "timestamp": parsed_time, "severity": level, "message": redact(message)[:4000],
        "timezone_assumed": bool(parsed_time and not re.search(r"(Z|[+-]\d\d:?\d\d)$", str(raw_time))),
        "exception": redact(str(row.get("exception") or row.get("exception_type") or ""))[:120],
        "service": redact(str(row.get("service") or row.get("logger") or ""))[:120],
        "request_id": redact(str(row.get("request_id") or row.get("trace_id") or ""))[:120],
        "status_code": int(status) if re.fullmatch(r"[1-5]\d\d", status) else None,
        "route": redact(str(row.get("route") or row.get("path") or ""))[:250],
        "method": "",
        "frames": [],
    }
    method = str(row.get("method") or "").upper()
    if method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "CONNECT", "TRACE"}:
        result["method"] = method
    trace = str(row.get("traceback") or row.get("stack_trace") or message)
    for line in trace.splitlines()[:100]:
        enrich(result, line)
    return result


def enrich(record, line):
    if match := FRAME.search(line):
        path, number, function = match.groups()
        clean = redact(path.replace("\\", "/"))
        clean = re.sub(r"(?i)(/Users/|/home/)[^/]+/", r"\1[REDACTED]/", clean)
        if len(record["frames"]) < 20 and len(number) <= 9:
            record["frames"].append({"path": clean[-350:], "line": int(number), "function": redact(function or "")[:160]})
    if match := EXCEPTION.match(line):
        record["exception"] = redact(match[1])[:120]
        record["message"] = redact(f"{match[1]}: {match[2]}")[:4000]
        if record["severity"] not in {"CRITICAL", "ERROR"}:
            record["severity"] = "ERROR"


def parse_logs(text, filename):
    stream = io.StringIO(text.lstrip("\ufeff"))
    suffix = filename.lower().rsplit(".", 1)[-1]
    if suffix == "csv":
        return [record_from(row, number) for number, row in bounded(csv.DictReader(stream), start=2)]
    if suffix == "json" and text.lstrip("\ufeff \r\n\t").startswith("["):
        rows = json.loads(text)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("JSON logs must contain an array of objects or one object per line.")
        return [record_from(row, number) for number, row in bounded(rows)]

    records = []
    current = None
    tracing = False
    for number, line in enumerate(stream, 1):
        line = line.rstrip()[:12000]
        if not line.strip():
            continue
        if line.lstrip().startswith("{"):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                if suffix in {"json", "jsonl", "ndjson"}:
                    raise ValueError(f"Malformed JSON on line {number}.") from None
            else:
                if isinstance(row, dict):
                    records.append(record_from(row, number))
                    current, tracing = None, False
                    if len(records) >= MAX_RECORDS:
                        break
                    continue
        if line.startswith("Traceback (most recent call last)"):
            if current is None or current["severity"] not in {"ERROR", "CRITICAL"} or current["frames"]:
                current = record_from({"message": "Python traceback", "severity": "ERROR"}, number)
                records.append(current)
            tracing = True
            continue
        if tracing and (line.startswith((" ", "\t")) or EXCEPTION.match(line)):
            enrich(current, line)
            continue
        tracing = False
        if len(records) >= MAX_RECORDS:
            break
        date = ISO.search(line[:42])
        level = LEVEL.search(line[:75])
        http = HTTP.search(line)
        message = line[level.end():].lstrip(" :|-]") if level else line
        current = record_from({
            "timestamp": date[0] if date else None, "severity": level[0] if level else "INFO",
            "message": message, "status_code": http[3] if http else None,
            "route": http[2] if http else None, "method": http[1] if http else None,
            "request_id": match[1] if (match := REQUEST.search(line)) else None,
        }, number)
        records.append(current)
    return records[:MAX_RECORDS]


def bounded(items, start=1):
    from itertools import islice

    return enumerate(islice(items, MAX_RECORDS), start)


def fingerprint(record):
    if not record["exception"] and record["severity"] not in {"ERROR", "CRITICAL"} and (record["status_code"] or 0) < 500:
        return None
    frame = record["frames"][-1] if record["frames"] else {}
    message = re.sub(r"\b\d+\b|\b[0-9a-f]{8,}\b", "#", record["message"].lower())
    key = "|".join((record["service"], record["exception"], frame.get("function", ""), frame.get("path", ""),
                    record["route"], message))
    return hashlib.sha256(key.encode()).hexdigest()[:20]


def correlator(graph):
    paths_by_suffix = {}
    routes = {}
    for node in graph["nodes"]:
        if node["kind"] == "api":
            routes.setdefault((node.get("method"), node.get("route")), []).append(node)
        elif node["kind"] != "module":
            paths_by_suffix.setdefault(node["path"], []).append(node)
    def correlate_group(records, commits, deployments, impacts):
        return correlate_indexed(records, paths_by_suffix, routes, graph["edges"], commits, deployments, impacts)

    return correlate_group


def correlate(records, graph, commits, deployments, impacts):
    return correlator(graph)(records, commits, deployments, impacts)


def correlate_indexed(records, paths_by_suffix, routes, edges, commits, deployments, impacts):
    matches = {}
    evidence = []
    for record in records:
        for frame in record["frames"]:
            parts = frame["path"].split("/")
            functions = []
            for index in range(len(parts)):
                if functions := paths_by_suffix.get("/".join(parts[index:]), []):
                    break
            candidates = [node for node in functions if node["line"] <= frame["line"] <= node["end"]]
            if candidates:
                node = min(candidates, key=lambda item: item["end"] - item["line"])
                matches[node["id"]] = node
                if len(evidence) < 40:
                    evidence.append({"record": record["id"], "component": node["id"], "path": node["path"], "line": frame["line"]})
        for node in routes.get((record["method"], record["route"]), []):
            matches[node["id"]] = node
    paths = {node["path"] for node in matches.values()}
    times = sorted(record["timestamp"] for record in records if record["timestamp"])
    correlated = []
    for commit in commits:
        touched = sorted(paths.intersection(commit.get("files", [])))
        if touched:
            correlated.append({**commit, "matched_paths": touched, "basis": "Repository path overlap"})
    deployment_rows = []
    if times:
        first = datetime.fromisoformat(times[0])
        for event in deployments:
            event_time = timestamp(event.get("timestamp"))
            if event_time is None:
                continue
            gap = (first - datetime.fromisoformat(event_time)).total_seconds()
            if 0 <= gap <= 48 * 3600:
                deployment_rows.append({"timestamp": event_time, "label": redact(str(event.get("label", ""))[:160]),
                                        "hours_before": round(gap / 3600, 2)})
    traced = {item["component"] for item in evidence}
    candidates = [
        {**node, "score": 80 if node["id"] in traced else 45,
         "basis": "Traceback location in this snapshot" if node["id"] in traced
         else "Exact HTTP method and route in the log"} for node in matches.values()
    ]
    candidates.sort(key=lambda item: (-item["score"], item["id"]))
    related = [{"id": impact["id"], "title": impact["title"]}
               for impact in impacts if paths.intersection(impact["result"].get("paths", []))]
    dependencies = list(islice((edge for edge in edges if edge["source"] in matches or edge["target"] in matches), 25))
    return {"evidence": evidence, "candidates": candidates, "commits": correlated[:15], "deployments": deployment_rows,
            "impact_reports": related[:15], "connections": dependencies, "first": times[0] if times else None,
            "last": times[-1] if times else None,
            "missing": ([] if evidence else ["No traceback frame matched a symbol in the selected snapshot."])
                       + ([] if times else ["No parseable event timestamp was supplied."]),
            "checks": ["Verify the deployed commit matches the selected snapshot.", "Inspect the failing input and trace the nearest matching frame.",
                       "Reproduce the failure in your own test environment and verify any candidate fix."]}
