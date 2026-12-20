"""Join bounded AST records without executing or resolving files on the host."""
import json
import os
import posixpath
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from threading import BoundedSemaphore

from .native_ast import SOURCES
from .native_links import NativeLinks
from ..languages import SUFFIXES, language

PARSER = Path(__file__).with_name("scripts.cjs")
SLOT = BoundedSemaphore(1)


def scripts(files):
    node = shutil.which("node")
    if not node or not SLOT.acquire(timeout=10):
        raise ValueError("Script parser unavailable or busy. Retry the scan.")
    try:
        data = [[path, files[path], language(path)] for path in sorted(files)]
        proc = subprocess.run(
            [node, "--max-old-space-size=128", str(PARSER)], input=json.dumps(data).encode(),
            env={k: os.environ[k] for k in ("SYSTEMROOT", "SystemRoot", "PATH") if k in os.environ},
            cwd=PARSER.parent, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, check=True,
        )
        return json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise ValueError("Script parsing exceeded safe limits or the parser is unavailable.") from error
    finally:
        SLOT.release()


def native(files):
    worker = Path(__file__).with_name("native_ast.py")
    if not SLOT.acquire(timeout=10):
        raise ValueError("Native parser is busy. Retry the scan.")
    try:
        data = [[path, files[path], language(path)] for path in sorted(files)]
        proc = subprocess.run(
            [sys.executable, "-I", str(worker)], input=json.dumps(data, ensure_ascii=False).encode(),
            env={key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ},
            cwd=worker.parent, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=True,
        )
        return json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise ValueError("Native parsing exceeded its limits or the pinned Tree-sitter wheels are unavailable.") from error
    finally:
        SLOT.release()


SCRIPT_LANGUAGES = set(SUFFIXES.values()) - {"Python"} - SOURCES
ANALYZERS = {**dict.fromkeys(SCRIPT_LANGUAGES, scripts), **dict.fromkeys(SOURCES, native)}


def local_path(path, spec, modules, aliases):
    if spec.startswith(("./", "../")):
        base = posixpath.join(posixpath.dirname(path), spec)
    else:
        roots = [root + spec[len(prefix):] for prefix, root in aliases.items() if spec.startswith(prefix)]
        if len(roots) != 1:
            return None
        base = roots[0]
    base = posixpath.normpath(base)
    if base.startswith(("../", "/")):
        return None
    if base in modules:
        return base
    for stem in (base, base + "/index"):
        hits = [stem + ext for ext, lang in SUFFIXES.items() if lang in SCRIPT_LANGUAGES | {"Python"} and stem + ext in modules]
        if hits:
            return hits[0] if len(hits) == 1 else None
    if base.endswith(".js") and base[:-3] + ".ts" in modules:
        return base[:-3] + ".ts"


def aliases_for(path, inventory):
    scopes = inventory.get("alias_scopes", {})
    parent = posixpath.dirname(path)
    while parent:
        if parent in scopes:
            return scopes[parent]
        parent = posixpath.dirname(parent)
    return inventory.get("aliases", {})


def join(files, python, node_limit, edge_limit, inventory=None):
    inventory = inventory or getattr(files, "inventory", {})
    batches = defaultdict(dict)
    for path, text in files.items():
        adapter = ANALYZERS.get(language(path), python)
        if language(path):
            batches[adapter][path] = text
    graph = python(batches.pop(python, {}))
    nodes = {n["id"]: n for n in graph["nodes"]}
    for n in nodes.values():
        n["language"] = "Python"
    refs = []
    declarations = []
    warnings = []
    for adapter, batch in batches.items():
        result = adapter(batch)
        graph["issues"].extend(result["issues"])
        graph["limited"] |= result["limited"]
        for n in result["nodes"]:
            if len(nodes) >= node_limit:
                graph["limited"] = True
                break
            if n["id"] not in nodes:
                nodes[n["id"]] = n
        refs.extend(result["refs"])
        declarations.extend(result.get("declaration_refs", []))
        warnings.extend(result.get("warnings", []))
    graph["nodes"] = list(nodes.values())
    modules = {n["path"]: n["module"] for n in nodes.values() if n["kind"] == "module"}
    exports = {(n["module"], n["exported"]): n["id"] for n in nodes.values() if n.get("exported")}
    routes = defaultdict(list)
    for n in nodes.values():
        if n["kind"] == "api" and n.get("httpEndpoint"):
            for endpoint in n.get("httpEndpoints", [n["httpEndpoint"]]):
                routes[endpoint].append(n["id"])
    native_refs = [ref for ref in refs if ref.get("lookup") and ref["source"] in nodes]
    resolver = NativeLinks(nodes, native_refs, modules)
    seen = {(e["source"], e["target"], e["kind"]) for e in graph["edges"]}
    request_coverage = Counter()
    for r in [*refs, *declarations]:
        src, kind, name = r["source"], r["kind"], r["target"]
        if src not in nodes:
            continue
        target, status, certainty = None, "unresolved", "static"
        if r.get("lookup"):
            target, status = resolver.resolve(r)
            certainty = status if target else "static"
        elif kind == "declares":
            target = name if name in nodes and name != src else None
        elif kind == "request":
            matches = routes.get(name, [])
            if len(matches) == 1:
                target = matches[0]
            elif matches:
                status = "ambiguous"
            reason = ("matched" if target else "ambiguous" if matches else
                      "unsupported" if name in {"dynamic or external endpoint", "shadowed request"} else "unmatched")
            request_coverage[reason] += 1
        elif r.get("ambiguous"):
            status = "ambiguous"
        elif kind == "import" or "spec" in r:
            path = local_path(r["path"], r.get("spec", name), modules, aliases_for(r["path"], inventory))
            mod = modules.get(path)
            target = mod if kind == "import" else exports.get((mod, r.get("symbol")))
        else:
            scope = nodes[src]["module"] if kind == "handles" else src
            while True:
                if scope + "#" + name in nodes:
                    target = scope + "#" + name
                    break
                if scope == nodes[src]["module"] or "#" not in scope:
                    break
                scope = scope.rpartition("#")[0]
        if not target:
            if len(graph["unresolved"]) < 250:
                graph["unresolved"].append(dict(source=src, name=name, path=r["path"], line=r["line"],
                                                kind=kind, status=status))
            continue
        key = (src, target, kind)
        if key in seen:
            continue
        if len(graph["edges"]) >= edge_limit:
            graph["limited"] = True
            break
        seen.add(key)
        edge = dict(source=src, target=target, kind=kind, line=r["line"], path=r["path"],
                    certainty=certainty, column=r["column"])
        if kind == "request":
            edge.update(endpoint=name, targetPath=nodes[target]["path"], targetLine=nodes[target]["line"])
        graph["edges"].append(edge)
    counts = Counter(nodes[modules[path]]["language"] if path in modules and "language" in nodes[modules[path]]
                     else language(path) for path in files if language(path))
    if warnings:
        graph["warnings"] = warnings[:250]
    failures = {i["path"] for i in graph["issues"]}
    graph["coverage"] = dict(languages=dict(counts), eligible=sum(counts.values()),
                             analyzed=len(modules.keys() - failures), failed=len(failures),
                             excluded=inventory.get("excluded", 0), unsupported=inventory.get("unsupported", {}))
    if "packages" in inventory:
        graph["packages"] = inventory["packages"]
    for field in ("aliases", "alias_scopes"):
        if inventory.get(field):
            graph[field] = inventory[field]
    graph["request_coverage"] = dict(request_coverage)
    return graph
