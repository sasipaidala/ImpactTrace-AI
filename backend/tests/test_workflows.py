import json
from unittest.mock import Mock

import pytest

from app import main, services
from app.api import workflow
from app.database import Repository, Snapshot
from app.engines import repomind, workflows
from app.integrations import gemini, github, semantic
from test_api import Client, PASSWORD, archive, client, route, wait_for_job  # noqa: F401
from test_polyglot import API

FILES = {
    "api.py": API.replace("    return []", "    if True:\n        return []\n    raise ValueError()"),
    "client.ts": 'export const load = () => fetch("/v1/items/list")',
    "App.tsx": 'import React from "react"; export function App(){return <main/>}',
    "schema.py": """from sqlalchemy import ForeignKey
from sqlalchemy.orm import mapped_column
class Member(Base):
    __tablename__ = "members"
    id = mapped_column(primary_key=True)
class Token(Base):
    __tablename__ = "tokens"
    member_id = mapped_column(ForeignKey("members.id"), nullable=False)
""",
    "main.c": "int helper(void){return 1;} int main(void){return helper();}",
    "main.cpp": "int helper(){return 1;} int main(){return helper();}",
    "Main.java": "class Main { public static void main(String[] args){ begin(); } static void begin() {} }",
    "other.js": 'const express = require("express"); const app = express(); function f() {} app.get("/x",f);',
}


def signup(browser, address):
    return browser.login("register", {"email": address, "name": "Workflow fixture", "password": PASSWORD})


def test_mixed_candidate_discovery_is_deterministic():
    graph = repomind.analyze(FILES)
    result = workflows.discover(graph, FILES)
    assert workflows.discover(graph, FILES) == result
    assert {"native-main-candidate", "java-main-candidate", "api-sequence", "http-route"} <= {
        candidate["kind"] for candidate in result["workflows"]
    }
    sequence = next(row for row in result["workflows"] if row["kind"] == "api-sequence")
    assert [row["kind"] for row in sequence["relationships"]] == ["request", "handles", "calls"]
    assert any(item["kind"] == "raise" for step in sequence["steps"] for item in step["signals"])
    assert any(item["kind"] == "if" for step in sequence["steps"] for item in step["signals"])
    token = next(row for row in result["entities"] if row["name"] == "tokens")
    assert token["columns"][0]["references"] == ["members.id"]
    assert token["columns"][0]["nullable"] is False
    assert any(row["name"] == "FastAPI" for row in result["frameworks"])


def test_cycle_fan_and_unresolved_counts():
    graph = repomind.analyze({
        "api.py": "def a(): b()\ndef b(): a()\ndef c(): external.missing()\n",
        "isolated.py": "value = 7",
    })
    result = workflows.discover(graph, {})["analytics"]
    assert result["cycles"] == 1
    assert result["isolated"] == 3
    assert result["unresolved_sample"] == 1
    top = next(row for row in result["hotspots"] if row["component"] == "api.a")
    assert top["fan_in"] == top["fan_out"] == top["reachable"] == 1
    assert result["strong_components"] == result["nodes"] - 1


def test_zip_job_persists_owner_scoped_workflows(client):  # noqa: F811
    signup(client, "workflow@example.test")
    status, repo = client.upload(route("repositories/upload"), "flows.zip", archive({"api.py": API}))
    assert status == 200
    snapshot = wait_for_job(client, repo["job"]["id"])
    path = route("workflows/" + snapshot)
    _, result = client.request("GET", path)
    assert result["snapshot"]["id"] == snapshot and result["workflows"]
    assert result["semantic_available"] is False
    with main.DB() as db:
        assert db.get(Snapshot, snapshot).findings["workflows"]["workflows"] == result["workflows"]
    assert client.request("POST", path, {"external": True})[0] == 403
    outsider = Client()
    signup(outsider, "workflow-other@example.test")
    assert outsider.request("GET", path)[0] == 404


@pytest.mark.parametrize("forbidden", [{"workflow": "W99"}, {"path": "absent.py"}, {"relationship": "E999"}, {"line": 999}])
def test_overlay_rejects_fabricated_structured_references(forbidden):
    row = {"workflow": "W1", "name": "Candidate", "summary": "A route delegates operation.",
           "verification": "Verify the behavior with a test."}
    with pytest.raises(gemini.GeminiError, match="invalid workflow"):
        workflow.validate_interpretation(json.dumps({"purpose": "Unknown", "observations": [row | forbidden]}), {"W1": "id"})


def test_consent_quota_fallback_and_semantic_cache(client, monkeypatch):  # noqa: F811
    owner = signup(client, "workflow-gemini@example.test")
    files = {"private-looking.py": API}
    with main.DB.begin() as db:
        repo = Repository(user_id=owner["id"], name="Fixture", origin="github", private=0,
                          url="https://github.com/example/synthetic")
        db.add(repo)
        db.flush()
        graph = repomind.analyze(files)
        graph["metrics"] = repomind.graph_metrics(graph)
        snap = services.store_snapshot(db, repo.id, files, "main", "f" * 40, graph)
    path = route("workflows/" + snap.id)
    for key, value in {"AI": True, "GEMINI_SEMANTIC_VERIFIED": True, "GEMINI_API_KEY": "fixture"}.items():
        monkeypatch.setattr(main.config, key, value)
    monkeypatch.setattr(github, "metadata", lambda *args: {"private": False})
    row = {"workflow": "W1", "name": "Entry", "summary": "Possible request flow", "verification": "Test response."}

    def generate(contents, _, _schema, validate, **options):
        assert "private-looking.py" not in contents and "/items" not in contents
        assert set(json.loads(contents)[0]) == {"workflow", "entry", "steps", "relationships"}
        assert json.loads(contents)[0]["steps"][0]["operation"] == "retrieve"
        return {"status": "complete", "serving_model": "fixture",
                "result": validate(json.dumps({"purpose": "Cannot determine", "observations": [row]}))}

    def attempt(*args, **kwargs):
        if provider.call_count == 1:
            raise gemini.GeminiError("rate_limit", "Try again shortly.")
        return generate(*args, **kwargs)

    provider = Mock(side_effect=attempt)
    monkeypatch.setattr(semantic, "generate", provider)
    assert client.request("POST", path, {})[0] == 403
    assert client.request("POST", path, {"external": True})[1]["status"] == "incomplete"
    assert client.request("GET", path)[1]["workflows"]
    status, first = client.request("POST", path, {"external": True})
    assert status == 200 and first["status"] == "complete"
    assert client.request("POST", path, {"external": True})[1] == first
    assert client.request("GET", path)[1]["interpretation"] == first
    assert provider.call_count == 2
    assert client.request("GET", route("architecture/" + snap.id))[1]["edges"]


def test_public_import_can_opt_in_to_automatic_interpretation(client, monkeypatch):  # noqa: F811
    import time

    signup(client, "workflow-import@example.test")
    url = "https://github.com/example/workflow"
    monkeypatch.setattr(github, "repository", lambda *args, **kwargs: {
        "url": url, "name": "workflow", "branch": "main", "revision": "c" * 40,
        "commits": [], "branches": [], "private": False,
    })
    monkeypatch.setattr(github, "public_archive", lambda *args, **kwargs: archive({"fixture/api.py": API}))
    monkeypatch.setattr(github, "metadata", lambda *args: {"private": False})
    for key, value in {"AI": True, "GEMINI_SEMANTIC_VERIFIED": True, "GEMINI_API_KEY": "fixture"}.items():
        monkeypatch.setattr(main.config, key, value)
    provider = Mock(return_value={"status": "complete", "result": {"purpose": "Fixture", "observations": []}})
    monkeypatch.setattr(semantic, "generate", provider)
    status, repo = client.request("POST", route("repositories/github"), {"url": url, "interpret_workflows": True})
    assert status == 200
    snapshot = wait_for_job(client, repo["job"]["id"])
    endpoint = route("workflows/" + snapshot)
    for _ in range(30):
        result = client.request("GET", endpoint)[1]
        if result["interpretation"]:
            break
        time.sleep(.04)
    assert result["interpretation"]["status"] == "complete"
    provider.assert_called_once()
    assert client.request("POST", route("repositories/github"), {"url": url, "interpret_workflows": True})[0] == 200
    provider.assert_called_once()


def test_step_projection_uses_only_fixed_lexicon_and_validates_step_scope():
    from app.engines import workflow_evidence

    source = """from fastapi import Security, HTTPException
from requests import get
def secret_name():
    Security(secret_dependency)
    get("https://internal.invalid")
    raise HTTPException(401, "identifier")
"""
    node = {"id": "secret_name", "path": "sensitive.py", "line": 3, "end": 6, "kind": "api", "method": "POST"}
    candidates = [{"entry": node["id"], "steps": [{"component": node["id"], "signals": [{"kind": "raise"}]}],
                   "relationships": []}]
    payload, refs = workflow_evidence.summarize(candidates, {node["id"]: node}, {node["path"]: source})
    assert payload[0]["steps"] == [{"step": "S1", "role": "endpoint", "operation": "submit",
                                   "signals": ["HTTP client operation", "HTTP error", "raises exception",
                                               "security dependency"]}]
    wire = json.dumps(payload)
    assert not any(value in wire for value in ("secret_name", "sensitive.py", "internal.invalid", "identifier"))
    row = {"workflow": "W1", "name": "Submission", "summary": "Possible submission",
           "verification": "Check authorization", "steps": [{"step": "S1", "explanation": "Calls a dependency"}]}
    parsed = workflow.validate_interpretation(json.dumps({"purpose": "Unknown", "observations": [row]}),
                                              {"W1": "workflow-id"}, refs)
    assert parsed["observations"][0]["steps"][0]["component"] == node["id"]
    row["steps"][0]["step"] = "S2"
    with pytest.raises(gemini.GeminiError, match="invalid workflow"):
        workflow.validate_interpretation(json.dumps({"purpose": "Unknown", "observations": [row]}),
                                         {"W1": "workflow-id"}, refs)
