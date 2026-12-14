"""Bounded, evidence-linked, repository-local Python analysis."""

import ast
import hashlib
from collections import defaultdict
from itertools import islice

from . import polyglot

NODE_LIMIT = 2200
EDGE_LIMIT = 6500
AST_LIMIT = 12000
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "route", "api_route"}
MODEL_BASES = {"Base", "DeclarativeBase", "SQLModel", "Model"}
DB_METHODS = {"add", "execute", "query", "delete", "commit", "flush", "scalars", "scalar", "get"}


def module_name(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".").removesuffix(".__init__")


def dotted(expr):
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        parent = dotted(expr.value)
        return f"{parent}.{expr.attr}" if parent else ""
    return ""


def signature(node):
    arguments = ast.unparse(node.args)
    suffix = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"({arguments}){suffix}"


def body_hash(node):
    body = ast.Module(body=node.body, type_ignores=[])
    return hashlib.sha256(ast.dump(body, include_attributes=False).encode()).hexdigest()[:24]


class Module(ast.NodeVisitor):
    def __init__(self, name, path, tree, line_count):
        self.name = name
        self.path = path
        self.tree = tree
        self.prefixes = {}
        # Only direct FastAPI declarations with literal local prefixes are eligible.
        routers = set()
        for stmt in tree.body if tree else []:
            if isinstance(stmt, ast.ImportFrom) and stmt.module == "fastapi":
                routers.update(a.asname or a.name for a in stmt.names if a.name in {"FastAPI", "APIRouter"})
            if isinstance(stmt, ast.Import) and any(a.name == "fastapi" for a in stmt.names):
                routers.update({"fastapi.FastAPI", "fastapi.APIRouter"})
        for stmt in tree.body if tree else []:
            if not isinstance(stmt, ast.Assign) or not isinstance(stmt.value, ast.Call):
                continue
            call = stmt.value
            if dotted(call.func) not in routers or any(k.arg is None for k in call.keywords):
                continue
            prefix = next((kw.value for kw in call.keywords if kw.arg == "prefix"), ast.Constant(""))
            if isinstance(prefix, ast.Constant) and isinstance(prefix.value, str):
                self.prefixes[dotted(stmt.targets[0])] = prefix.value
        mounted = set()
        for stmt in tree.body if tree else []:
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
                call = stmt.value
                if dotted(call.func).endswith(".include_router") and call.args:
                    key = dotted(call.args[0])
                    prefix = next((kw.value for kw in call.keywords if kw.arg == "prefix"), ast.Constant(""))
                    if key in self.prefixes:
                        if (key not in mounted and isinstance(prefix, ast.Constant)
                                and isinstance(prefix.value, str) and not any(k.arg is None for k in call.keywords)):
                            mounted.add(key)
                            self.prefixes[key] = prefix.value + self.prefixes[key]
                        else:
                            del self.prefixes[key]
        self.scope = [name]
        self.classes = []
        self.nodes = []
        self.references = []
        self.aliases = defaultdict(dict)
        self.add(name, name.split(".")[-1], "module", 1, line_count)

    def add(self, key, label, kind, line, end, **extra):
        self.nodes.append({
            "id": key, "label": label, "kind": kind, "path": self.path,
            "line": line, "end": end, "module": self.name, **extra,
        })

    def visit_Import(self, node):
        scope = self.scope[-1]
        for item in node.names:
            local = item.asname or item.name.split(".")[0]
            self.aliases[scope][local] = item.name if item.asname else local
            self.references.append((scope, item.name, "import", node.lineno, True))

    def visit_ImportFrom(self, node):
        scope = self.scope[-1]
        package = self.name.split(".") if self.path.endswith("/__init__.py") else self.name.split(".")[:-1]
        if node.level > len(package):
            return
        if node.level:
            base = ".".join((*package[:len(package) - node.level + 1], *([node.module] if node.module else [])))
        else:
            base = node.module or ""
        for item in node.names:
            if item.name != "*":
                target = ".".join(filter(None, (base, item.name)))
                self.aliases[scope][item.asname or item.name] = target
                self.references.append((scope, target, "import", node.lineno, True))
            elif base:
                self.references.append((scope, base, "import", node.lineno, True))

    def visit_ClassDef(self, node):
        key = f"{self.scope[-1]}.{node.name}"
        bases = [dotted(base) for base in node.bases]
        kind = "model" if any(base.split(".")[-1] in MODEL_BASES for base in bases) else "class"
        self.add(key, node.name, kind, node.lineno, node.end_lineno, column=node.col_offset + 1,
                 endColumn=node.end_col_offset + 1, bases=bases, body_hash=body_hash(node))
        for base in bases:
            if base:
                self.references.append((key, base, "inherits", node.lineno, False))
        self.scope.append(key)
        self.classes.append(key)
        for child in node.body:
            self.visit(child)
        self.classes.pop()
        self.scope.pop()

    def visit_FunctionDef(self, node):
        key = f"{self.scope[-1]}.{node.name}"
        kind = "method" if self.classes and self.scope[-1] == self.classes[-1] else "function"
        first_line = min([node.lineno, *(dec.lineno for dec in node.decorator_list)])
        complexity = 1 + sum(isinstance(child, (ast.If, ast.For, ast.While, ast.AsyncFor, ast.ExceptHandler, ast.IfExp, ast.Match))
                             for child in ast.walk(node))
        self.add(key, node.name, kind, first_line, node.end_lineno, column=node.col_offset + 1,
                 endColumn=node.end_col_offset + 1, signature=signature(node), complexity=complexity, body_hash=body_hash(node),
                 decorators=[ast.unparse(decorator)[:180] for decorator in node.decorator_list])
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute) or not dec.args:
                continue
            path = dec.args[0]
            if dec.func.attr not in ROUTE_METHODS or not isinstance(path, ast.Constant) or not isinstance(path.value, str):
                continue
            if not path.value.startswith("/"):
                continue
            methods = [dec.func.attr.upper()]
            if dec.func.attr in {"route", "api_route"}:
                configured = next((kw.value for kw in dec.keywords if kw.arg == "methods"), None)
                values = configured.elts if isinstance(configured, (ast.List, ast.Tuple, ast.Set)) else []
                methods = [str(value.value).upper() for value in values if isinstance(value, ast.Constant)] or ["GET"]
            for method in methods:
                label = f"{method} {path.value}"
                route_id = f"{key}::{label}"
                self.add(route_id, label, "api", dec.lineno, node.end_lineno, handler=key, route=path.value, method=method)
                receiver = dotted(dec.func.value)
                if receiver in self.prefixes:
                    self.nodes[-1]["httpEndpoint"] = f"{method} {self.prefixes[receiver]}{path.value}"
                self.references.append((route_id, key, "handles", dec.lineno, True))
        self.scope.append(key)
        for child in node.body:
            self.visit(child)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node):
        called = dotted(node.func)
        if called:
            scope = self.scope[-1]
            parent_class = self.classes[-1] if self.classes else ""
            if parent_class and called.startswith(("self.", "cls.")):
                called = parent_class + called[called.index("."):]
            self.references.append((scope, called, "calls", node.lineno, False))
            database = called.rsplit(".", 1)
            if len(database) == 2 and database[1] in DB_METHODS:
                for arg in node.args[:2]:
                    model = dotted(arg.func if isinstance(arg, ast.Call) else arg)
                    if model:
                        self.references.append((scope, model, "database", node.lineno, False))
        self.generic_visit(node)


def resolve(module, scope, name, nodes):
    if name in nodes:
        return name
    root, _, rest = name.partition(".")
    context = scope
    while context == module.name or context.startswith(f"{module.name}."):
        alias = module.aliases.get(context, {}).get(root)
        if alias:
            candidate = f"{alias}.{rest}" if rest else alias
            return candidate if candidate in nodes else None
        candidate = f"{context}.{name}"
        if candidate in nodes:
            return candidate
        context = context.rpartition(".")[0]
    return None


def analyze(files: dict[str, str], *, parsed=None, inventory=None) -> dict:
    def python(batch):
        return analyze_python(batch, parsed=parsed)
    return polyglot.join(files, python, NODE_LIMIT, EDGE_LIMIT, inventory)


def analyze_python(files, *, parsed=None):
    modules, issues, nodes = [], [], {}
    for path, source in sorted(files.items()):
        name = module_name(path)
        if name in nodes:
            issues.append({"path": path, "line": 1, "message": f"Duplicate module name {name}"})
            continue
        try:
            tree = parsed[path] if parsed and path in parsed else ast.parse(source, filename=path)
            if sum(1 for _ in islice(ast.walk(tree), AST_LIMIT + 1)) > AST_LIMIT:
                raise ValueError("File exceeds AST complexity limit")
            module = Module(name, path, tree, max(1, len(source.splitlines())))
            module.visit(tree)
        except (SyntaxError, ValueError, RecursionError) as error:
            message = error.msg if isinstance(error, SyntaxError) else str(error)
            issues.append({"path": path, "line": getattr(error, "lineno", None) or 1, "message": message})
            module = Module(name, path, None, max(1, len(source.splitlines())))
        modules.append(module)
        for node in module.nodes:
            if len(nodes) >= NODE_LIMIT:
                break
            if node["id"] in nodes:
                issues.append({"path": path, "line": node["line"], "message": f"Repeated definition {node['id']}"})
                continue
            nodes[node["id"]] = node
    edges, unresolved = {}, []
    for module in modules:
        for scope, target, kind, line, absolute in module.references:
            if scope not in nodes:
                continue
            resolved = target if absolute and target in nodes else None
            if absolute and kind == "import" and not resolved:
                parent = target
                while "." in parent and not resolved:
                    parent = parent.rpartition(".")[0]
                    resolved = parent if parent in nodes else None
            if not absolute:
                resolved = resolve(module, scope, target, nodes)
            if kind == "database" and (not resolved or nodes[resolved]["kind"] != "model"):
                continue
            if not resolved:
                if len(unresolved) < 250 and (kind != "calls" or "." in target):
                    unresolved.append({"source": scope, "name": target, "kind": kind, "path": module.path, "line": line})
                continue
            if resolved == scope and kind == "import":
                continue
            certainty = "inferred" if kind == "database" or nodes[scope]["kind"] == "api" else "static"
            if nodes[resolved]["module"].split(".")[-1] in {"service", "services"} and kind == "calls":
                kind = "service"
            key = (scope, resolved, kind)
            if key not in edges and len(edges) < EDGE_LIMIT:
                edges[key] = {"source": scope, "target": resolved, "kind": kind, "line": line,
                              "path": module.path, "certainty": certainty}
    return {"nodes": list(nodes.values()), "edges": list(edges.values()), "issues": issues, "unresolved": unresolved,
            "limited": len(nodes) >= NODE_LIMIT or len(edges) >= EDGE_LIMIT}


def graph_metrics(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}
    modules = {node["module"] for node in nodes.values()}
    links = {(nodes[edge["source"]]["module"], nodes[edge["target"]]["module"]) for edge in graph["edges"]}
    links = {(source, target) for source, target in links if source != target}
    try:
        import networkx as nx
    except ImportError:
        return local_metrics(modules, links)
    directed = nx.DiGraph()
    directed.add_nodes_from(sorted(modules))
    directed.add_edges_from(sorted(links))
    groups = list(nx.strongly_connected_components(directed))
    cycles = []
    for group in groups:
        if len(group) > 1:
            path = nx.find_cycle(directed.subgraph(group))
            cycles.append([path[0][0], *(target for _, target in path)])
    condensation = nx.condensation(directed, groups)
    degrees = {name: {"in": directed.in_degree(name), "out": directed.out_degree(name)} for name in sorted(modules)}
    return {"cycles": cycles, "depth": nx.dag_longest_path_length(condensation) if modules else 0,
            "degrees": degrees, "isolated": sorted(nx.isolates(directed)),
            "clusters": [sorted(group) for group in groups if len(group) > 1]}


def local_metrics(modules, links):
    from graphlib import TopologicalSorter

    outgoing = {module: set() for module in modules}
    incoming = {module: set() for module in modules}
    for source, target in links:
        outgoing[source].add(target)
        incoming[target].add(source)

    def reachable(start, adjacency):
        seen, waiting = {start}, [start]
        while waiting:
            fresh = adjacency[waiting.pop()] - seen
            waiting.extend(fresh)
            seen.update(fresh)
        return seen

    group_for, clusters, cycles = {}, [], []
    for module in sorted(modules):
        if module in group_for:
            continue
        group = reachable(module, outgoing) & reachable(module, incoming)
        group_for.update(dict.fromkeys(group, module))
        if len(group) > 1:
            clusters.append(sorted(group))
            queue = [[module, sorted(outgoing[module] & group)[0]]]
            visited = set()
            for path in queue:
                if path[-1] == module:
                    cycles.append(path)
                    break
                if path[-1] not in visited:
                    visited.add(path[-1])
                    queue.extend([*path, peer] for peer in sorted(outgoing[path[-1]] & group))
    parents = {name: set() for name in set(group_for.values())}
    for source, target in links:
        a, b = group_for[source], group_for[target]
        if a != b:
            parents[b].add(a)
    depth = {}
    for node in TopologicalSorter(parents).static_order():
        depth[node] = max((depth[parent] + 1 for parent in parents[node]), default=0)
    return {"cycles": cycles, "clusters": clusters, "depth": max(depth.values(), default=0),
            "degrees": {module: {"in": len(incoming[module]), "out": len(outgoing[module])} for module in sorted(modules)},
            "isolated": sorted(module for module in modules if not incoming[module] and not outgoing[module])}
