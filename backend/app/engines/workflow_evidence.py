"""Project owner-scoped source evidence onto fixed, anonymous provider categories."""
import ast
from collections import defaultdict

OPERATIONS = {"GET": "retrieve", "HEAD": "metadata", "POST": "submit", "PUT": "replace",
              "PATCH": "update", "DELETE": "remove", "OPTIONS": "capability inquiry"}
ROLES = {"api": "endpoint", "component": "user interface", "model": "data model", "module": "module",
         "function": "function", "method": "method", "class": "class"}
LINKS = {"request": "HTTP request", "handles": "route dispatch", "calls": "call", "service": "service call",
         "database": "model operation", "event": "event binding"}
SYNTAX = {"if": "condition", "ifexp": "condition", "match": "condition", "try": "exception boundary",
          "excepthandler": "exception handling", "raise": "raises exception", "return": "returns"}
IMPORTS = {
    "fastapi": {"Depends": "dependency boundary", "Security": "security dependency",
                "HTTPException": "HTTP error"},
    "fastapi.security": {name: "authentication scheme" for name in
                         ("OAuth2PasswordBearer", "OAuth2AuthorizationCodeBearer", "HTTPBearer",
                          "HTTPBasic", "APIKeyHeader", "APIKeyCookie")},
    "pydantic": {"field_validator": "validation declaration", "model_validator": "validation declaration"},
    "httpx": {name: "HTTP client operation" for name in ("get", "post", "put", "patch", "delete", "request")},
    "requests": {name: "HTTP client operation" for name in ("get", "post", "put", "patch", "delete", "request")},
    "sqlalchemy": {"select": "query construction", "insert": "insert construction",
                   "update": "update construction", "delete": "delete construction"},
}
LIMIT = 18


def python_categories(source):
    try:
        tree = ast.parse(source)
    except (ValueError, SyntaxError, RecursionError):
        return []
    bindings = {}
    writes = defaultdict(int)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            writes[node.id] += 1
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.arg)):
            writes[node.arg if isinstance(node, ast.arg) else node.name] += 1
    for statement in tree.body:
        if isinstance(statement, ast.ImportFrom) and not statement.level and statement.module in IMPORTS:
            for item in statement.names:
                if item.name in IMPORTS[statement.module]:
                    bindings[item.asname or item.name] = IMPORTS[statement.module][item.name]
        elif isinstance(statement, ast.Import):
            for item in statement.names:
                if item.name in IMPORTS and "." not in item.name:
                    alias = item.asname or item.name
                    bindings.update({alias + "." + name: category for name, category in IMPORTS[item.name].items()})
    result = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else (
            func.value.id + "." + func.attr if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else "")
        if name in bindings and not writes[name.partition(".")[0]]:
            result.append((node.lineno, bindings[name]))
    return result


def summarize(candidates, nodes, sources):
    """Return only constants, bounded ordinals and opaque references."""
    payload, step_refs = [], {}
    categories = {path: python_categories(content) for path, content in sources.items() if path.lower().endswith(".py")}
    for number, candidate in enumerate(candidates[:6], 1):
        key = f"W{number}"
        steps, positions, refs = [], {}, {}
        for ordinal, row in enumerate(candidate["steps"][:LIMIT], 1):
            node = nodes.get(row["component"])
            if not node:
                continue
            ref = f"S{ordinal}"
            positions[node["id"]] = ref
            refs[ref] = node["id"]
            endpoint = node.get("httpEndpoint", "")
            verb = (node.get("method") or endpoint.partition(" ")[0]) if node["kind"] == "api" else ""
            tags = {SYNTAX[item["kind"]] for item in row["signals"] if item["kind"] in SYNTAX}
            tags.update(category for line, category in categories.get(node["path"], [])
                        if node["line"] <= line <= node["end"])
            steps.append({"step": ref, "role": ROLES.get(node["kind"], "component"),
                          "operation": OPERATIONS.get(verb), "signals": sorted(tags)})
        relations = []
        for edge in candidate["relationships"]:
            if edge["kind"] in LINKS and edge["source"] in positions and edge["target"] in positions:
                relations.append({"from": positions[edge["source"]], "to": positions[edge["target"]],
                                  "type": LINKS[edge["kind"]], "inferred": edge["certainty"] != "static"})
        step_refs[key] = refs
        payload.append({"workflow": key, "entry": positions.get(candidate["entry"]),
                        "steps": steps, "relationships": relations[:24]})
    return payload, step_refs
