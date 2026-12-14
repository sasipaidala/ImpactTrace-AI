"""Functional fixtures for real native grammars. No fixture is compiled or executed."""
import json

import httpx
import pytest

from app import services
from app.engines import impacttrace, native_ast, repomind
from app.integrations import registries, semantic
from test_polyglot import bundle


JAVA = {
    "src/Contract.java": "package demo; interface Contract { int get(int n); }",
    "src/Base.java": "package demo; class Base {}",
    "src/Api.java": """package demo;
import demo.Contract;
@RestController
@RequestMapping("/api")
class Api extends Base implements Contract {
    Api() {}
    @GetMapping(path="/orders") public int get(int n) { return run(1); }
    int run(int value) { return value; }
    int run(String value) { return 0; }
}
record Order(int id) {}
enum State { READY }
""",
}
C = {
    "include/math.h": "int add(int value);\n#define SCALE(x) ((x)*2)\ntypedef struct Coord { int x; } Coord;",
    "src/math.c": '#include "../include/math.h"\nint add(int amount) { return SCALE(amount); }',
    "src/main.c": '#include "../include/math.h"\n#include <stdio.h>\nint main(void) { return add(4); }',
    "src/types.c": "union Data { int i; }; enum Event { START }; int global_count;",
}
CPP = {
    "app/cart.hpp": """namespace shop {
struct Base {};
class Cart : public Base {
public:
    Cart();
    ~Cart();
    int sum(int x) const;
    int sum(char x) const;
};
int score(int amount);
}
""",
    "app/cart.cc": """#include "cart.hpp"
namespace shop {
Cart::Cart() {}
Cart::~Cart() {}
int Cart::sum(int v) const { return score(v); }
int Cart::sum(char v) const { return 0; }
int score(int n) { return n + 1; }
template<class T> T identity(T n) { return n; }
}
""",
    "app/run.cxx": '#include "cart.hpp"\nint main() { return shop::score(1); }',
    "app/empty.hxx": "namespace shop {}",
}


def analyze(files):
    return repomind.analyze(bundle(files))


@pytest.mark.parametrize(("files", "language"), [(JAVA, "Java"), (C, "C"), (CPP, "C++")])
def test_zip_pure_repository_and_determinism(files, language):
    graph = analyze(files)
    assert graph == analyze(files)
    assert graph["coverage"]["languages"] == {language: len(files)}
    assert graph["coverage"]["analyzed"] == len(files)
    assert not graph["issues"]


def test_java_overloads_inheritance_and_spring_client():
    graph = analyze({**JAVA, "ui.tsx": 'export const get = () => fetch("/api/orders")'})
    nodes = {node["id"]: node for node in graph["nodes"]}
    route = nodes["Java:demo.Api#get(int)"]
    assert route["httpEndpoint"] == "GET /api/orders" and route["line"] == 7
    assert {"class", "interface", "package", "constructor", "record", "enum", "method"} <= {n["kind"] for n in nodes.values()}
    links = {(edge["source"], edge["kind"], edge["target"]) for edge in graph["edges"]}
    assert ("Java:demo.Api", "inherits", "Java:demo.Base") in links
    assert ("Java:demo.Api", "implements", "Java:demo.Contract") in links
    assert (route["id"], "calls", "Java:demo.Api#run(int)") in links
    assert (route["id"], "calls", "Java:demo.Api#run(String)") not in links
    assert any(edge["kind"] == "request" and edge["target"] == route["id"] for edge in graph["edges"])


def test_c_headers_definitions_macro_and_impact():
    files = bundle(C)
    graph = repomind.analyze(files)
    node, = [node for node in graph["nodes"] if node["id"] == "C:add(int)"]
    assert node["path"] == "src/math.c" and node["definition"]
    assert node["locations"] == [{"path": "include/math.h", "line": 1, "end": 1, "definition": False}]
    assert {"struct", "union", "enum", "typedef", "global"} <= {item["kind"] for item in graph["nodes"]}
    edges = {(e["source"], e["kind"], e["target"]) for e in graph["edges"]}
    assert ("C:main()", "calls", node["id"]) in edges
    assert (node["id"], "calls", "C:include/math.h#SCALE") in edges
    assert ("C:src/main.c", "include", "C:include/math.h") in edges
    assert any(item["name"] == "stdio.h" for item in graph["unresolved"])
    result = impacttrace.simulate(files, graph, "src/math.c", files["src/math.c"].replace("SCALE(amount)", "amount"))
    assert "C:main()" in {item["id"] for item in result["affected"]}
    assert result["linksRemoved"]


def test_cpp_namespaces_templates_and_declarations():
    graph = analyze(CPP)
    nodes = {node["id"]: node for node in graph["nodes"]}
    for key in ("C++:shop::Cart::Cart()", "C++:shop::Cart::~Cart()", "C++:shop::Cart::sum(int) const",
                "C++:shop::Cart::sum(char) const"):
        assert nodes[key]["definition"] and nodes[key]["locations"][0]["path"] == "app/cart.hpp"
    assert any(node.get("template") for node in graph["nodes"])
    assert any(edge["kind"] == "inherits" and edge["target"] == "C++:shop::Base" for edge in graph["edges"])
    assert any(edge["source"] == "C++:main()" and edge["target"] == "C++:shop::score(int)" for edge in graph["edges"])


def test_ambiguous_header_call_and_malformed_source():
    graph = analyze({**JAVA, **C, **CPP, "common.h": "int both(void);",
                     "broken.java": "class Broken { void f( {",
                     "choose.cpp": "int choose(int x); int choose(float x); int run(int x) { return choose(x); }",
                     "script.jsx": "export function Card() { return <div/> }",
                     "api.py": "def status(): return 200", "script.js": "export const n=0",
                     "types.ts": "export interface Data {x:number}", "view.tsx": "export const V=()=> <i/>"})
    assert {"Python", "Java", "C", "C++", "TSX", "JSX", "JavaScript", "TypeScript", "C/C++ header"} <= set(graph["coverage"]["languages"])
    assert any("dialect is uncertain" in warning["message"] for warning in graph["warnings"])
    assert any(row["path"] == "broken.java" and row["line"] >= 1 for row in graph["issues"])
    assert any(row["name"] == "choose" and row["status"] == "ambiguous" for row in graph["unresolved"])
    assert not any(edge["source"] == "C++:run(int)" and edge["kind"] == "calls" for edge in graph["edges"])


def test_native_parser_budget_and_archive_guard(monkeypatch):
    monkeypatch.setattr(native_ast, "MAX_VISITS", 4)
    state = native_ast.analyze([["main.c", "int add(int x) { return x; }", "C"]])
    assert state["limited"] and "traversal limit" in state["issues"][0]["message"]
    with pytest.raises(ValueError, match="size or file limit"):
        bundle({"main.cpp": "/" + "x" * (256 * 1024)})


def test_maven_and_native_manifests_are_bounded_local_data():
    files = bundle({"Main.java": JAVA["src/Api.java"],
                    "pom.xml": '<project xmlns="http://maven.apache.org/POM/4.0.0"><dependencies><dependency>'
                               '<groupId>test.group</groupId><artifactId>core</artifactId><version>1.0.0</version>'
                               '</dependency></dependencies></project>',
                    "build.gradle.kts": 'implementation("test.group:tool:2.2.0")',
                    "conanfile.txt": "[requires]\nfmt/8.1.1",
                    "CMakeLists.txt": "find_package(Foo 1.2 REQUIRED)",
                    "vcpkg.json": '{"dependencies":["zlib",{"name":"fmt","version>=":"9.0.0"}]}'})
    rows = repomind.analyze(files)["packages"]
    assert {(row["ecosystem"], row["name"]) for row in rows} == {
        ("Maven", "test.group:core"), ("Maven", "test.group:tool"), ("Conan", "fmt"),
        ("CMake", "Foo"), ("vcpkg", "zlib"), ("vcpkg", "fmt"),
    }
    assert services.file_revision(files)
    assert list(registries.manifest_inventory({"pom.xml": '<!DOCTYPE x [<!ENTITY j SYSTEM "file:///x">]><project/>'})) == []


def test_maven_metadata_and_osv_are_provider_grounded():
    def respond(request):
        if request.url.host == "repo.maven.apache.org":
            assert request.url.path == "/maven2/test/group/core/maven-metadata.xml"
            return httpx.Response(200, text="<metadata><groupId>test.group</groupId><artifactId>core</artifactId>"
                                  "<versioning><release>2.0.0</release></versioning></metadata>")
        assert json.loads(request.content) == {"version": "1.0.0", "package": {"name": "test.group:core", "ecosystem": "Maven"}}
        return httpx.Response(200, json={"vulns": []})
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        assert registries.latest(client, "Maven", "test.group:core")["latest"] == "2.0.0"
        assert not registries.advisories(client, "Maven", "test.group:core", "1.0.0")["observations"]
