import io
import stat
import zipfile

import pytest

from app.engines import impacttrace, incidentbrain, repomind
from app.reports import report_bytes
from app.security.inputs import read_archive, redact


def archive(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as project:
        for name, text in files.items():
            project.writestr(name, text)
    return output.getvalue()


@pytest.mark.parametrize(("files", "message"), [
    ({"/".join(["folder"] * 32 + ["source.py"]): "value = 1"}, "unsafe path"),
    ({"source.py": b"value = 1\0"}, "binary Python source"),
    ({"source.py": "x" * (256 * 1024 + 1)}, "source.*limit"),
])
def test_archive_source_limits(files, message):
    with pytest.raises(ValueError, match=message):
        read_archive(archive(files), 300)


def test_archive_checks_directory_size_before_opening_zip(monkeypatch):
    import app.security.inputs as inputs

    data = archive({"source.py": "value = 1"})
    monkeypatch.setattr(inputs, "ZIP_DIRECTORY_LIMIT", 10)
    with pytest.raises(ValueError, match="directory size"):
        read_archive(data, 300)


def test_scoped_relative_alias_nested_and_duplicate_names():
    graph = repomind.analyze({
        "lib/api.py": "from .tasks import run as start\n\nasync def main():\n    def nested():\n        return start()\n    nested()\n",
        "lib/tasks.py": "def run():\n    return 1\n",
        "lib/other.py": "def run():\n    return 2\n",
    })
    edges = {(edge["source"], edge["target"]): edge for edge in graph["edges"]}
    assert edges[("lib.api.main.nested", "lib.tasks.run")]["line"] == 5
    assert edges[("lib.api.main", "lib.api.main.nested")]["kind"] == "calls"
    assert ("lib.api.main.nested", "lib.other.run") not in edges
    assert graph["issues"] == []


def test_routes_database_inheritance_and_cycle_metrics():
    graph = repomind.analyze({
        "p/a.py": "from . import b\nfrom fastapi import APIRouter\nrouter = APIRouter()\n"
                  "class Order(b.Base):\n    pass\n@router.get('/order')\ndef fetch():\n    return b.read()\n",
        "p/b.py": "from .a import Order\nclass Base:\n    pass\ndef read():\n    return Order()\n",
    })
    assert any(node["kind"] == "api" and node["label"] == "GET /order" for node in graph["nodes"])
    assert any(edge["kind"] == "inherits" for edge in graph["edges"])
    metrics = repomind.graph_metrics(graph)
    assert metrics["clusters"] == [["p.a", "p.b"]]
    assert metrics["cycles"][0][0] == metrics["cycles"][0][-1]
    assert metrics["depth"] == 0


def test_parser_retains_bad_source_and_capture_unresolved():
    graph = repomind.analyze({"bad.py": "def broken(:\n", "valid.py": "import external_tool\nexternal_tool.run()\n"})
    assert graph["issues"][0]["path"] == "bad.py"
    assert any(row["name"] == "external_tool.run" for row in graph["unresolved"])
    assert len(graph["nodes"]) == 2


def test_impact_paths_diff_and_heuristic_are_deterministic():
    files = {
        "pricing.py": "def total(x):\n    return x + 1\n",
        "service.py": "from pricing import total\ndef calculate(x):\n    return total(x)\n",
        "server.py": "import service\ndef request(x):\n    return service.calculate(x)\n",
    }
    graph = repomind.analyze(files)
    impact = impacttrace.compute(graph, selection="pricing.total")
    assert impact["direct"] > 0
    assert impact["indirect"] > 0
    assert any(item["chain"] == ["server.request", "service.calculate", "pricing.total"] for item in impact["affected"])
    assert 0 <= impact["score"] <= 100
    assert impact == impacttrace.compute(graph, selection="pricing.total")
    result = impacttrace.simulate(files, graph, "pricing.py", "def total(x, factor=1):\n    return x * factor\n")
    assert any(item["change"] == "signature changed" for item in result["changes"])
    assert impacttrace.parse_diff(result["diff"])["pricing.py"]["ranges"]
    with pytest.raises(ValueError, match="Python syntax at line"):
        impacttrace.simulate(files, graph, "pricing.py", "def total(")


def test_diff_maps_edits_without_counting_context_or_new_lines_as_base_evidence():
    files = {"calc.py": "def first():\n    return 1\n\ndef nearby():\n    return 2\n"}
    graph = repomind.analyze(files)
    diff = (
        "--- a/calc.py\n+++ b/calc.py\n@@ -1,5 +1,7 @@\n"
        " def first():\n-    return 1\n+    value = 1\n+    total = value + 1\n+    return total\n"
        " \n def nearby():\n     return 2\n"
    )
    changes = impacttrace.parse_diff(diff)
    assert changes["calc.py"]["ranges"] == [[2, 1, 2, 3]]
    result = impacttrace.compute(graph, changes)
    assert {root["id"] for root in result["roots"]} == {"calc", "calc.first"}


def test_hunk_payload_that_looks_like_headers_keeps_the_actual_file():
    diff = (
        "--- a/alpha.py\n+++ b/alpha.py\n@@ -3,2 +3,2 @@\n"
        "--- sample.py\n+++ sample.py\n same context\n"
        "--- a/beta.py\n+++ b/beta.py\n@@ -1 +1 @@\n-before\n+after\n"
    )
    assert impacttrace.parse_diff(diff) == {
        "alpha.py": {"old_path": "alpha.py", "ranges": [[3, 1, 3, 1]]},
        "beta.py": {"old_path": "beta.py", "ranges": [[1, 1, 1, 1]]},
    }


def test_log_formats_timestamps_and_fingerprints():
    text = (
        "2026-12-10T12:00:00+05:30 ERROR Processing request 56\n"
        'Traceback (most recent call last):\n  File "/srv/a.py", line 2, in work\n'
        'ValueError: invalid request 56 password="sample secret"\n'
        '2026-12-10T06:30:05Z INFO: 127.0.0.1 - "GET /check HTTP/1.1" 200\n'
    )
    rows = incidentbrain.parse_logs(text, "worker.log")
    assert len(rows) == 2
    assert rows[0]["timestamp"] == "2026-12-10T06:30:00+00:00"
    assert rows[0]["frames"] == [{"path": "/srv/a.py", "line": 2, "function": "work"}]
    assert rows[1]["status_code"] == 200
    assert "sample secret" not in rows[0]["message"]
    assert incidentbrain.fingerprint(rows[0])
    assert incidentbrain.fingerprint(rows[1]) is None
    assert incidentbrain.parse_logs('severity,message\nERROR,"Example CSV"', "log.csv")[0]["severity"] == "ERROR"
    assert incidentbrain.parse_logs('[{"severity":"WARNING","message":"Example JSON"}]', "log.json")[0]["message"] == "Example JSON"
    assert incidentbrain.parse_logs('{"severity":"INFO","message":"Example JSONL"}\n', "log.jsonl")[0]["severity"] == "INFO"


def test_time_proximity_alone_does_not_create_a_root_cause():
    row = incidentbrain.parse_logs("2026-12-10T09:00:00Z ERROR ValueError: example", "events.log")[0]
    row["id"] = "evidence-1"
    graph = repomind.analyze({"a.py": "def work():\n    return 1\n"})
    result = incidentbrain.correlate([row], graph,
                                    [{"sha": "12345678", "files": ["a.py"]}],
                                    [{"timestamp": "2026-12-10T08:59:00Z", "label": "release"}], [])
    assert result["deployments"]
    assert not result["candidates"]
    assert not result["commits"]


def test_structural_rename_requires_matching_body_and_interface():
    before = {"utils.py": "def original(value):\n    return value * 4\n"}
    graph = repomind.analyze(before)
    result = impacttrace.simulate(before, graph, "utils.py", "def replacement(value):\n    return value * 4\n")
    assert any(item["change"] == "possible rename" for item in result["changes"])


def test_long_impact_paths_keep_true_depth_with_bounded_evidence():
    nodes = [{"id": str(number), "kind": "function", "path": "chain.py"} for number in range(100)]
    edges = [{"source": str(number + 1), "target": str(number)} for number in range(99)]
    result = impacttrace.compute({"nodes": nodes, "edges": edges, "unresolved": []}, selection="0")
    assert result["depth"] == 99
    assert result["indirect"] == 98
    assert len(result["affected"][-1]["chain"]) == 31


def test_zip_skips_sensitive_and_unsupported_files():
    files = {"lib/alpha.py": "a = 4\n", ".git/ignored.py": "s = 1\n",
             "lib/credentials.py": "s = 2\n", "lib/settings.json": "{}"}
    assert read_archive(archive(files), 20) == {"lib/alpha.py": "a = 4\n"}
    with pytest.raises(ValueError, match="file limit"):
        read_archive(archive({"first.py": "x=1", "next.py": "x=2"}), 1)


@pytest.mark.parametrize("name", ["../outside.py", "/outside.py", "C:/outside.py", "src\\outside.py"])
def test_zip_rejects_unsafe_names(name):
    data = archive({name.replace("\\", "/"): "x=1"})
    if "\\" in name:
        data = data.replace(name.replace("\\", "/").encode(), name.encode())
    with pytest.raises(ValueError, match="unsafe"):
        read_archive(data, 2)


def test_zip_rejects_symbolic_links():
    result = io.BytesIO()
    item = zipfile.ZipInfo("alias.py")
    item.create_system = 3
    item.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(result, "w") as out:
        out.writestr(item, "target.py")
    with pytest.raises(ValueError, match="unsafe"):
        read_archive(result.getvalue(), 1)


def test_pdf_header_and_redaction():
    text = redact("api_key=placeholder123 bot@team.example postgres://example:test@fake/db")
    assert "placeholder123" not in text and "team.example" not in text and "postgres://" not in text
    data = report_bytes("Incident R123", [("Notes", ["Evidence line 1", "password=fixture-value"])])
    assert data.startswith(b"%PDF-")
    assert b"%%EOF" in data[-40:]
    assert b"fixture-value" not in data
