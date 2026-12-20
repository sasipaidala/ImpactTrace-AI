import io
import zipfile

import pytest

from app.engines import impacttrace, repomind
from app.security.inputs import read_archive


def bundle(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return read_archive(buf.getvalue(), 300)


API = """from fastapi import FastAPI, APIRouter
app = FastAPI()
router = APIRouter(prefix="/items")
@router.get("/list")
def items():
    return service()
def service():
    return []
app.include_router(router, prefix="/v1")
"""


def test_client_contract_and_reverse_impact():
    files = bundle({
        "api.py": API,
        "tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./src/*"]}}}',
        "src/client/index.ts": 'export interface Item { id: number }\nexport type Items = Item[]\n'
                               'export const load = () => fetch("/v1/items/list")',
        "App.tsx": 'import {load as query} from "@/client"; export function App(){query();return <main/>}',
        "legacy.rb": "class Ignored; end", "node_modules/bad.ts": "!", "secrets.js": "!", "out/main.js": "!",
    })
    graph = repomind.analyze(files)
    assert graph == repomind.analyze(files)
    assert graph["coverage"]["unsupported"] == {"Ruby": 1}
    assert graph["coverage"]["analyzed"] == 3 and graph["coverage"]["excluded"] == 5
    assert {"interface", "type", "component"} <= {n["kind"] for n in graph["nodes"]}
    request, = [e for e in graph["edges"] if e["kind"] == "request"]
    assert (request["line"], request["targetLine"], request["endpoint"]) == (3, 4, "GET /v1/items/list")
    result = impacttrace.compute(graph, selection="api.service")
    assert "TSX:App.tsx#App" in {n["id"] for n in result["affected"]}
    proposed = impacttrace.simulate(files, graph, "src/client/index.ts",
                                    'export const load = () => fetch("/different")')
    assert any(kind == "request" for _, kind, _ in proposed["linksRemoved"])
    assert not proposed["linksAdded"]
    assert proposed["roots"]
    assert "/different" not in files["src/client/index.ts"]


def test_commonjs_jsx_and_express():
    graph = repomind.analyze({
        "run.js": 'const express = require("express"); const app = express();'
                  'const {start} = require("./lib"); function handler(){start()} app.get("/x", handler)',
        "lib.js": "export function start(){}; class Worker { run(){start()} }",
        "View.jsx": 'import {start} from "./lib"; export const View = () => <button onClick={start}/>',
    })
    assert not graph["issues"]
    assert {"method", "class", "component", "api"} <= {n["kind"] for n in graph["nodes"]}
    assert {"calls", "handles", "import"} <= {e["kind"] for e in graph["edges"]}


def test_unresolved_endpoints_are_not_edges():
    files = {"api.py": API, "other.py": API,
             "service.ts": 'import axios from "axios";axios.get("/v1/items/list");'
                           'fetch("/v1/items/list",{method:"POST"});fetch(url);fetch("https://example.org")'}
    graph = repomind.analyze(files)
    assert not any(e["kind"] == "request" for e in graph["edges"])
    assert any(r.get("status") == "ambiguous" for r in graph["unresolved"])
    del files["other.py"]
    assert sum(e["kind"] == "request" for e in repomind.analyze(files)["edges"]) == 1


def test_parse_failures_and_archive_limits():
    with pytest.raises(ValueError, match="No supported"):
        bundle({"only.rs": "fn main() {}"})
    with pytest.raises(ValueError, match="binary"):
        bundle({"x.ts": b"\x00\x01"})
    graph = repomind.analyze({"bad.ts": "function (", "valid.mjs": "throw Error('never run')"})
    assert graph["coverage"]["failed"] == 1
    assert graph["issues"][0]["path"] == "bad.ts"
    with pytest.raises(ValueError, match="Proposed source"):
        impacttrace.simulate({"x.js": "let x=1"}, graph, "x.js", "const = ;")


def test_language_paths_preserved_in_diff():
    assert "page.jsx" in impacttrace.parse_diff("--- a/page.jsx\n+++ b/page.jsx\n@@ -1 +1 @@")
    assert not impacttrace.parse_diff("--- a/page.exe\n+++ b/page.exe\n@@ -1 +1 @@")


def test_bound_aliases_and_no_dependencies_from_excluded_directories():
    from app.services import file_revision

    files = {"app.ts": 'import {load} from "@/client";load()', "src/client.ts": "export function load(){}"}
    a = bundle({**files, "tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./src/*"]}}}'})
    b = bundle({**files, "tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["../bad/*"]}}}'})
    assert file_revision(a) != file_revision(b)
    assert repomind.analyze(a)["edges"] and not repomind.analyze(b)["edges"]


def test_multiple_literal_mounts_are_resolved_and_shadowed_fetch_is_conservative():
    graph = repomind.analyze({
        "server.py": API + 'app.include_router(router, prefix="/v2")',
        "client.js": 'function first() { fetch("/v1/items/list") } function second() { fetch("/v2/items/list") }',
    })
    assert {e["endpoint"] for e in graph["edges"] if e["kind"] == "request"} == {
        "GET /v1/items/list", "GET /v2/items/list",
    }
    graph = repomind.analyze({"server.py": API, "client.js": 'function caller(fetch){fetch("/v1/items/list")}'})
    assert graph["request_coverage"] == {"unsupported": 1}
    assert not any(e["kind"] == "request" for e in graph["edges"])


def test_cjs_export_and_react_classification():
    graph = repomind.analyze({
        "jobs.cjs": "function run(){}; module.exports={run}",
        "entry.js": 'const jobs = require("./jobs.cjs"); jobs.run()',
        "x.tsx": "export function Total(){ return 2 }",
    })
    assert any(e["target"] == "JavaScript:jobs.cjs#run" for e in graph["edges"])
    assert not any(n["kind"] == "component" for n in graph["nodes"])
