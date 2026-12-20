"""Bounded workflow candidates derived from canonical relationships and static syntax."""
import ast
import hashlib
import json
from collections import Counter, defaultdict, deque

import networkx as nx

VERSION = 1
MAX_WORKFLOWS = 40
MAX_STEPS = 24
FLOW_KINDS = {"handles", "calls", "service", "request", "database", "event"}
FRAMEWORKS = {"fastapi": "FastAPI", "flask": "Flask", "django": "Django", "react": "React",
              "react-dom": "React", "express": "Express", "org.springframework": "Spring"}


def identify(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=True).encode()).hexdigest()[:24]


def evidence(path, line, kind):
    return {"id": identify(path, line, kind), "path": path, "line": line, "kind": kind}


def python_patterns(files):
    frameworks, entities, signals, entries = {}, [], defaultdict(list), []
    for path, source in sorted(files.items()):
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            continue
        orm = set()
        for stmt in tree.body:
            if isinstance(stmt, ast.ImportFrom):
                module = stmt.module or ""
                if not stmt.level and module in {"sqlalchemy", "sqlalchemy.orm"}:
                    orm.update(item.asname or item.name for item in stmt.names
                               if item.name in {"Column", "mapped_column", "ForeignKey"})
                    orm.update("foreign:" + (item.asname or item.name) for item in stmt.names if item.name == "ForeignKey")
                base = module.split(".")[0]
                if not stmt.level and base in FRAMEWORKS:
                    frameworks.setdefault(FRAMEWORKS[base], evidence(path, stmt.lineno, "import"))
            if isinstance(stmt, ast.Import):
                for item in stmt.names:
                    base = item.name.split(".")[0]
                    if base in FRAMEWORKS:
                        frameworks.setdefault(FRAMEWORKS[base], evidence(path, stmt.lineno, "import"))
        pending = [(tree, True)]
        while pending:
            node, top = pending.pop()
            if isinstance(node, (ast.If, ast.IfExp, ast.Match, ast.Try, ast.ExceptHandler, ast.Raise, ast.Return)):
                if len(signals[path]) < 256:
                    signals[path].append(evidence(path, node.lineno, type(node).__name__.lower()))
            if top and isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                test = node.test
                if (isinstance(test.left, ast.Name) and test.left.id == "__name__" and len(test.ops) == 1
                        and isinstance(test.ops[0], ast.Eq) and isinstance(test.comparators[0], ast.Constant)
                        and test.comparators[0].value == "__main__"):
                    entries.append(evidence(path, node.lineno, "python-main-guard"))
            pending.extend((child, node is tree) for child in reversed(list(ast.iter_child_nodes(node))))
        for statement in tree.body:
            if not isinstance(statement, ast.ClassDef) or not orm or len(entities) >= 32:
                continue
            table, columns = None, []
            for item in statement.body:
                target = item.target if isinstance(item, ast.AnnAssign) else (
                    item.targets[0] if isinstance(item, ast.Assign) and len(item.targets) == 1 else None)
                if not isinstance(target, ast.Name):
                    continue
                value = item.value
                if target.id == "__tablename__" and isinstance(value, ast.Constant):
                    if isinstance(value.value, str) and value.value.isidentifier():
                        table = value.value
                if not isinstance(value, ast.Call) or not isinstance(value.func, ast.Name) or value.func.id not in orm:
                    continue
                if value.func.id.startswith("foreign:") or "foreign:" + value.func.id in orm or len(columns) >= 32:
                    continue
                flags = {k.arg: k.value.value for k in value.keywords
                         if isinstance(k.value, ast.Constant) and type(k.value.value) is bool}
                refs = [arg.args[0].value for arg in value.args if isinstance(arg, ast.Call)
                        and isinstance(arg.func, ast.Name) and "foreign:" + arg.func.id in orm
                        and arg.args and isinstance(arg.args[0], ast.Constant) and isinstance(arg.args[0].value, str)
                        and len(arg.args[0].value.split(".")) == 2
                        and all(part.isidentifier() for part in arg.args[0].value.split("."))]
                columns.append({"name": target.id, "primary": flags.get("primary_key", False),
                                "unique": flags.get("unique"), "nullable": flags.get("nullable"),
                                "references": refs[:2], "evidence": evidence(path, item.lineno, "orm-column")})
            if table and columns:
                entities.append({"id": identify(path, statement.lineno, "entity"), "name": table, "columns": columns,
                                 "evidence": evidence(path, statement.lineno, "orm-table")})
    return frameworks, entities, signals, entries


def discover(graph, files):
    nodes = {node["id"]: node for node in graph["nodes"]}
    outgoing = defaultdict(list)
    for edge in sorted(graph["edges"], key=lambda row: (row["source"], row["line"], row["target"], row["kind"])):
        if edge["kind"] in FLOW_KINDS and edge["source"] in nodes and edge["target"] in nodes:
            outgoing[edge["source"]].append({**edge, "id": identify(edge["source"], edge["target"], edge["kind"],
                                                                    edge["path"], edge["line"])})
    frameworks, entities, signals, entries = python_patterns(files)
    for row in graph.get("unresolved", []):
        if row.get("kind") == "import":
            name = row.get("name", "")
            for prefix, title in FRAMEWORKS.items():
                if name == prefix or name.startswith((prefix + "/", prefix + ".")):
                    frameworks.setdefault(title, evidence(row["path"], row["line"], "import"))

    seeds = {}
    for key, node in sorted(nodes.items()):
        if any(edge["kind"] == "request" for edge in outgoing.get(key, [])):
            seeds[key] = "api-sequence"
        elif node["kind"] == "api":
            seeds[key] = "http-route"
        elif (node["kind"] == "function" and node.get("qualified") == "main"
              and node.get("definition") and node.get("language") in {"C", "C++"}):
            seeds[key] = "native-main-candidate"
        elif (node["kind"] == "method" and node.get("defined_name") == "main" and node.get("static")
              and node.get("definition") and node.get("language") == "Java"):
            seeds[key] = "java-main-candidate"
    for entry in entries:
        for node in nodes.values():
            if node["path"] == entry["path"] and node["kind"] == "module":
                seeds.setdefault(node["id"], entry["kind"])
                break
    result = []
    for root, kind in sorted(seeds.items(), key=lambda item: (item[1] != "api-sequence", item[0]))[:MAX_WORKFLOWS]:
        queue = deque([root])
        visited = {root}
        steps, links = [], []
        seen_links = set()
        while queue and len(steps) < MAX_STEPS:
            current = queue.popleft()
            node = nodes[current]
            local = [item for item in signals[node["path"]]
                     if node["line"] <= item["line"] <= node["end"]][:8]
            steps.append({"component": current, "evidence": evidence(node["path"], node["line"], node["kind"]),
                          "signals": local})
            for edge in outgoing[current][:12]:
                target = edge["target"]
                if target not in visited and len(visited) < MAX_STEPS:
                    queue.append(target)
                    visited.add(target)
                if target in visited and edge["id"] not in seen_links and len(links) < 60:
                    links.append(edge)
                    seen_links.add(edge["id"])
        result.append({"id": identify(kind, root), "kind": kind, "entry": root, "name": nodes[root]["label"],
                       "steps": steps, "relationships": links, "classification": "static-candidate"})
    directed = nx.DiGraph()
    directed.add_nodes_from(nodes)
    directed.add_edges_from((row["source"], row["target"]) for row in graph["edges"]
                            if row["source"] in nodes and row["target"] in nodes)
    strong = list(nx.strongly_connected_components(directed))
    rank = sorted(directed, key=lambda key: (-directed.degree(key), key))[:16]
    sample = min(16, len(nodes))
    centrality = (nx.betweenness_centrality(directed, k=sample, seed=0) if sample else {}) if len(nodes) <= 1500 else {}
    stats = {"betweenness_sample": sample if centrality else 0, "nodes": len(nodes), "relationships": len(graph["edges"]), "unique_pairs": directed.number_of_edges(),
             "strong_components": len(strong), "cycles": sum(len(group) > 1 or directed.has_edge(next(iter(group)), next(iter(group)))
                                                             for group in strong),
             "weak_components": nx.number_weakly_connected_components(directed),
             "isolated": nx.number_of_isolates(directed), "unresolved_sample": len(graph.get("unresolved", [])),
             "kinds": dict(Counter(node["kind"] for node in nodes.values())),
             "hotspots": [{"component": key, "fan_in": directed.in_degree(key), "fan_out": directed.out_degree(key),
                           "degree_centrality": round(directed.degree(key) / max(1, len(nodes) - 1), 5),
                           "betweenness": round(centrality[key], 5) if key in centrality else None,
                           "reachable": len(nx.descendants(directed, key))}
                          for key in rank]}
    return {"version": VERSION, "status": "partial" if graph.get("limited") or graph.get("issues") else "available",
            "workflows": result, "candidate_count": len(seeds),
            "frameworks": [{"name": name, "evidence": ref} for name, ref in sorted(frameworks.items())],
            "entities": entities, "analytics": stats, "request_coverage": graph.get("request_coverage", {})}
