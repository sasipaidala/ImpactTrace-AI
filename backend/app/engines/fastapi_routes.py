"""Infer literal FastAPI paths from repository-local router declarations and mounts."""

import ast
from collections import Counter, defaultdict

MAX_MOUNTS = 8
MAX_DEPTH = 24


def literal_prefix(call):
    if any(keyword.arg is None for keyword in call.keywords):
        return None
    value = next((kw.value for kw in call.keywords if kw.arg == "prefix"), ast.Constant(""))
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        if value.value == "" or (value.value.startswith("/") and not value.value.endswith("/")):
            return value.value
    return None


def declarations(modules, dotted, bound_name):
    routers = {}
    known_fastapi = {"fastapi.FastAPI": "app", "fastapi.APIRouter": "router"}
    for module in modules:
        body = module.tree.body if module.tree else []
        assignments = [(target.id, stmt.value) for stmt in body if isinstance(stmt, (ast.Assign, ast.AnnAssign))
                       for target in (stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target])
                       if isinstance(target, ast.Name)]
        counts = Counter(name for name, _ in assignments)
        for name, call in assignments:
            if counts[name] != 1 or not isinstance(call, ast.Call):
                continue
            callee = dotted(call.func)
            kind = known_fastapi.get(bound_name(module, module.name, callee))
            if kind:
                routers[f"{module.name}.{name}"] = kind, literal_prefix(call)
    return routers


def mounts(modules, routers, dotted, bound_name, local_name):
    parents = defaultdict(list)

    def receiver(module, name):
        scoped = f"{module.name}.{name}"
        alias = bound_name(module, module.name, name)
        return scoped if scoped in routers else local_name(module, alias, routers) if alias else None

    for module in modules:
        for stmt in module.tree.body if module.tree else []:
            if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
                continue
            call = stmt.value
            if not isinstance(call.func, ast.Attribute) or call.func.attr != "include_router":
                continue
            child_expr = call.args[0] if call.args else next((kw.value for kw in call.keywords if kw.arg == "router"), None)
            parent, child = receiver(module, dotted(call.func.value)), receiver(module, dotted(child_expr))
            if child and routers[child][0] == "router":
                # An unknown mount target or runtime prefix is not a concrete endpoint.
                if len(parents[child]) <= MAX_MOUNTS:
                    parents[child].append((parent, literal_prefix(call), module.name, stmt.lineno))
    return parents, receiver


def apply_routes(modules, nodes, dotted, bound_name, local_name):
    routers = declarations(modules, dotted, bound_name)
    parents, receiver = mounts(modules, routers, dotted, bound_name, local_name)

    def prefixes(key, source, line):
        # Stay bounded even when an adversarial mount graph has many alternate paths.
        pending = [(key, "", frozenset(), source, line)]
        complete = set()
        steps = 0
        while pending and steps < MAX_MOUNTS * MAX_DEPTH:
            current, suffix, visited, inner_source, inner_line = pending.pop()
            steps += 1
            if current in visited or len(visited) >= MAX_DEPTH:
                continue
            kind, own = routers[current]
            if own is None:
                continue
            if kind == "app":
                complete.add(own + suffix)
                if len(complete) > MAX_MOUNTS:
                    return []
            elif len(parents[current]) <= MAX_MOUNTS:
                pending.extend((parent, prefix + own + suffix, visited | {current}, mount_source, mount_line)
                               for parent, prefix, mount_source, mount_line in reversed(parents[current])
                               if parent and prefix is not None
                               and (mount_source != inner_source or mount_line > inner_line))
        return sorted(complete) if not pending else []

    for module in modules:
        for identifier, route_receiver in module.route_receivers.items():
            node = nodes.get(identifier)
            if node is None:
                continue
            ref = receiver(module, route_receiver)
            if not ref:
                # Empty decorator paths only have a static meaning on a known FastAPI router.
                if not node["route"]:
                    nodes.pop(identifier)
                continue
            endpoints = [f'{node["method"]} {prefix}{node["route"]}'
                         for prefix in prefixes(ref, module.name, node["line"])
                         if (prefix or node["route"]) and len(prefix) + len(node["route"]) <= 500]
            if endpoints:
                node.update(httpEndpoint=endpoints[0], httpEndpoints=endpoints, label=" | ".join(endpoints))
            elif not node["route"]:
                node["label"] = f'{node["method"]} (router root)'
