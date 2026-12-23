"""Change mapping and cycle-safe reverse traversal."""

import ast
import difflib
import re
from collections import Counter, defaultdict, deque
from itertools import chain as concatenate

from .repomind import analyze
from ..languages import language

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_diff(diff):
    changes = {}
    old_path = ""
    path = ""
    old_line = new_line = old_left = new_left = 0
    edit = None
    for line in diff.splitlines():
        marker = line[:1]
        if old_left or new_left:
            if marker == "\\":
                continue  # Unified diff's no-newline annotation consumes neither side.
            old_step = int(marker in {"-", " "})
            new_step = int(marker in {"+", " "})
            if (old_step or new_step) and old_step <= old_left and new_step <= new_left:
                if marker == " ":
                    edit = None
                else:
                    if edit is None:
                        # A zero-length range in a hunk names the preceding line.
                        edit = [old_line, 0, new_line, 0]
                        changes[path]["ranges"].append(edit)
                    edit[1] += old_step
                    edit[3] += new_step
                old_line += old_step
                new_line += new_step
                old_left -= old_step
                new_left -= new_step
                continue
            old_left = new_left = 0

        if line.startswith("diff --git "):
            old_path, path = "", ""
        elif line.startswith("--- "):
            old_path = line[4:].split("\t")[0].removeprefix("a/")
            path = ""
        elif line.startswith("+++ "):
            new_path = line[4:].split("\t")[0].removeprefix("b/")
            path = old_path if new_path == "/dev/null" else new_path
            if language(path):
                changes.setdefault(path, {"old_path": old_path, "ranges": []})
        elif path in changes and (match := HUNK.match(line)):
            left, count, right, new_count = match.groups()
            old_line, new_line = int(left), int(right)
            old_left, new_left = int(count or 1), int(new_count or 1)
            edit = None
    return changes


def structural_renames(old_nodes, new_nodes, removed, added):
    frequencies = Counter(old_nodes[key].get("body_hash") for key in removed)
    additions = defaultdict(list)
    for key in added:
        additions[new_nodes[key].get("body_hash")].append(key)
    matches = []
    for key in sorted(removed):
        old = old_nodes[key]
        fingerprint = old.get("body_hash")
        if not fingerprint or frequencies[fingerprint] != 1:
            continue
        alternatives = [candidate for candidate in additions[fingerprint]
                        if all(old.get(field) == new_nodes[candidate].get(field)
                               for field in ("kind", "signature", "bases"))]
        if len(alternatives) == 1:
            matches.append((key, alternatives[0]))
    return matches


def compute(graph, changes=None, selection=None, next_graph=None, test_coverage=None):
    next_graph = next_graph or graph
    old_nodes = {node["id"]: node for node in graph["nodes"]}
    new_nodes = old_nodes if next_graph is graph else {node["id"]: node for node in next_graph["nodes"]}
    nodes = old_nodes if next_graph is graph else old_nodes | new_nodes
    changed = {selection} if selection in nodes else set()
    changed_paths = set()
    structural = []
    if selection in nodes:
        chosen = nodes[selection]
        changed_paths.add(chosen["path"])
        if chosen["kind"] == "module":
            changed.update(node["id"] for node in nodes.values() if node["path"] == chosen["path"])
    for path, record in (changes or {}).items():
        old_path = record["old_path"]
        changed_paths.add(path)
        sides = [(old_nodes, old_path, 0)]
        if next_graph is not graph:
            sides.append((new_nodes, path, 2))
        for lookup, file, idx in sides:
            candidates = [(node, location) for node in lookup.values()
                          for location in (node, *node.get("locations", [])) if location["path"] == file]
            for node, location in candidates:
                for limit in record["ranges"]:
                    start, count = limit[idx:idx + 2]
                    if not count:
                        if next_graph is graph and node["kind"] == "module":
                            changed.add(node["id"])
                        continue
                    start = max(start, 1)
                    end = start + max(count - 1, 0)
                    if start <= location["end"] and end >= location["line"]:
                        changed.add(node["id"])
            if not record["ranges"]:
                changed.update(node["id"] for node, _ in candidates if node["kind"] == "module")
        if next_graph is not graph:
            before = {key for key, node in old_nodes.items() if node["kind"] != "module" and any(item["path"] == old_path for item in (node, *node.get("locations", [])))}
            after = {key for key, node in new_nodes.items() if node["kind"] != "module" and any(item["path"] == path for item in (node, *node.get("locations", [])))}
            removed, added = before - after, after - before
            for old, new in structural_renames(old_nodes, new_nodes, removed, added):
                structural.append({"component": f"{old} → {new}", "change": "possible rename"})
                removed.remove(old)
                added.remove(new)
            for key in sorted(removed):
                structural.append({"component": key, "change": "removed"})
            for key in sorted(added):
                structural.append({"component": key, "change": "added"})
            for key in sorted(before & after):
                for field in ("signature", "bases", "decorators", "route"):
                    if old_nodes[key].get(field) != new_nodes[key].get(field):
                        structural.append({"component": key, "change": f"{field} changed"})
            old_imports = {edge["target"] for edge in graph["edges"] if edge["path"] == old_path and edge["kind"] in {"import", "include"}}
            new_imports = {edge["target"] for edge in next_graph["edges"] if edge["path"] == path and edge["kind"] in {"import", "include"}}
            if old_imports != new_imports:
                structural.append({"component": path, "change": "resolved imports changed"})

    reverse = defaultdict(set)
    edges = graph["edges"] if next_graph is graph else concatenate(graph["edges"], next_graph["edges"])
    for edge in edges:
        reverse[edge["target"]].add(edge["source"])
    distances = dict.fromkeys(sorted(changed), 0)
    parents = {}
    queue = deque(distances)
    while queue:
        current = queue.popleft()
        for dependent in sorted(reverse[current]):
            if dependent not in distances:
                distances[dependent] = distances[current] + 1
                parents[dependent] = current
                queue.append(dependent)
    affected = []
    chains = {}
    for key, distance in distances.items():
        if key in changed:
            continue
        parent = parents[key]
        prefix = chains.get(parent, [parent])
        path = [key, *prefix[:29]]
        chains[key] = path
        affected.append({**nodes[key], "distance": distance, "chain": [*path, "…"] if distance >= 30 else path})
    affected.sort(key=lambda row: (row["distance"], row["id"]))

    keys = distances.keys()
    depth = max(distances.values(), default=0)
    api = any(nodes[key]["kind"] == "api" for key in keys)
    database = any(nodes[key]["kind"] == "model" for key in keys)
    auth_change = any(re.search(r"\b(auth|security|login|token)\b", key.replace("_", " "), re.I) for key in changed)
    contract = any(entry["change"] == "signature changed" or "::" in entry["component"] for entry in structural)
    factors = [
        ("Affected components", min(30, 3 * len(affected))),
        ("Propagation depth", min(16, 4 * depth)),
        ("Change connectivity", min(12, 2 * sum(len(reverse[key]) for key in changed))),
        ("API surface", 12 if api else 0), ("Database model", 10 if database else 0),
        ("Authentication surface", 10 if auth_change else 0), ("Interface change", 10 if contract else 0),
    ]
    if test_coverage is not None:
        factors.append(("Supplied coverage below 60%", 5 if test_coverage < 60 and changed else 0))
    score = min(100, sum(points for _, points in factors))
    return {
        "score": score, "risk": "High" if score >= 65 else "Moderate" if score >= 30 else "Low",
        "roots": [nodes[key] for key in sorted(changed)], "affected": affected,
        "direct": sum(row["distance"] == 1 for row in affected),
        "indirect": sum(row["distance"] > 1 for row in affected), "depth": depth,
        "factors": [{"label": label, "points": points} for label, points in factors],
        "changes": structural, "paths": sorted(changed_paths), "unresolved": len(graph["unresolved"]),
        "checks": ["Run unit tests for the changed symbols.", "Exercise direct dependent components with representative inputs."]
                  + (["Verify request and response contracts for the affected routes."] if api else [])
                  + (["Validate schema expectations and transaction behavior."] if database else []),
    }


def simulate(files, graph, path, proposed):
    if path not in files:
        raise ValueError("Select a file from this snapshot.")
    try:
        parsed = {path: ast.parse(proposed, filename=path)} if language(path) == "Python" else {}
    except (SyntaxError, ValueError, RecursionError) as error:
        line = getattr(error, "lineno", None) or 1
        raise ValueError(f"Python syntax at line {line}: {getattr(error, 'msg', str(error))}") from error
    diff = "\n".join(difflib.unified_diff(files[path].splitlines(), proposed.splitlines(),
                                         f"a/{path}", f"b/{path}", lineterm=""))
    new_graph = analyze({**files, path: proposed}, parsed=parsed,
                        inventory={field: graph[field] for field in ("aliases", "alias_scopes") if field in graph})
    issue = next((item for item in new_graph["issues"] if item["path"] == path), None)
    if issue:
        raise ValueError(f"Proposed source at line {issue['line']}: {issue['message']}")
    result = compute(graph, changes=parse_diff(diff), next_graph=new_graph)
    def links(data):
        return {(e["source"], e["kind"], e["target"]) for e in data["edges"]}

    before, after = links(graph), links(new_graph)
    python_syntax_changed = None
    if path in parsed:
        try:
            original = ast.parse(files[path], type_comments=True)
            candidate = ast.parse(proposed, type_comments=True)
            python_syntax_changed = ast.dump(original) != ast.dump(candidate)
        except (SyntaxError, ValueError, RecursionError):
            # Type-comment parsing is optional evidence, not a condition for a valid simulation.
            pass
    return {**result, "diff": diff, "linksAdded": sorted(after - before)[:50],
            "linksRemoved": sorted(before - after)[:50], "python_syntax_changed": python_syntax_changed}
