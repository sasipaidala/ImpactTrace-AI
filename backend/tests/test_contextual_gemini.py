"""Context selectors resolve owned evidence while the provider sees typed facts."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import select

from app import main
from app.database import Impact, Incident, Repository, Snapshot
from app.integrations import github
from test_api import Client, approve_ai, client, route  # noqa: F401
from test_gemini_access import developer, sdk, snapshot
from test_health import OBSERVATION


@pytest.fixture
def selected(client, monkeypatch):  # noqa: F811
    owner = developer(client, "context")
    approve_ai(client, monkeypatch, owner)
    snap = snapshot(owner)
    monkeypatch.setattr(github, "metadata", lambda *args: {"private": False})
    with main.DB.begin() as db:
        analyses = {}
        for kind in ("component", "simulation", "pull-request"):
            row = Impact(snapshot_id=snap, kind=kind, title="Private analysis note", result={
                "score": 8, "direct": 1, "indirect": 1, "depth": 2, "unresolved": 250,
                "affected": [{"id": "api.items", "distance": 2}],
                "diff": "Never send this proposed source",
                "git": {"files": [{"path": "private-name.py", "additions": 2, "deletions": 0}]},
                "python_syntax_changed": True if kind == "simulation" else None,
            })
            db.add(row)
            db.flush()
            analyses[kind] = row.id
        incident = Incident(snapshot_id=snap, fingerprint="selected", details={
            "title": "Private log marker", "message": "Do not transmit this raw log",
            "count": 4, "candidates": [{"id": "api.items", "basis": "Private cause marker"}],
            "severity": "error", "evidence": [{"line": 5}],
        })
        db.add(incident)
        db.flush()
        workflow = db.get(Snapshot, snap).findings["workflows"]["workflows"][0]
        choices = {
            "architecture": {"area": "architecture"},
            "dependency": {"area": "dependencies", "component": "api.items"},
            "code": {"area": "code", "path": "api.py", "line": 4, "end": 5, "topic": "execution logic"},
            "impact": {"area": "impact", "id": analyses["component"]},
            "simulation": {"area": "simulation", "id": analyses["simulation"]},
            "pull request": {"area": "pull-request", "id": analyses["pull-request"]},
            "incident": {"area": "incident", "id": incident.id},
            "health": {"area": "health"},
            "workflow": {"area": "workflow", "id": workflow["id"]},
            "step": {"area": "workflow", "id": workflow["id"], "component": workflow["steps"][0]["component"]},
        }
    return snap, choices


@pytest.mark.parametrize(("choice", "fact", "value"), [
    ("architecture", "endpoints", 1), ("dependency", "role", "function"), ("code", "returns", 1),
    ("impact", "analysis_kind", "component"), ("simulation", "analysis_kind", "simulation"),
    ("pull request", "additions", 2), ("incident", "event_count", 4), ("health", "verified_packages", 0),
    ("workflow", "selected_step", False), ("step", "selected_step", True),
])
def test_context_generates_only_typed_evidence_and_reuses_cache(client, monkeypatch, selected, choice, fact, value):  # noqa: F811
    snap, choices = selected
    provider = sdk(monkeypatch)
    endpoint = route(f"repository-health/{snap}")
    request = {"stage": "semantic", "external": True, "context": choices[choice]}
    assert client.request("POST", endpoint, request | {"external": False})[1]["status"] == "request_consent"
    status, result = client.request("POST", endpoint, request)
    assert status == 200 and result["status"] == "complete"
    assert result["serving_model"] == "gemini-3.1-flash-lite"
    sent = provider.call_args.kwargs["contents"]
    payload = json.loads(sent)
    assert any(row["facts"].get(fact) == value for row in payload["evidence"])
    assert len(payload["evidence"]) <= 12
    for forbidden in ("api.py", "api.items", "/items", "Private", "raw log", "42", "private-name.py", snap):
        assert forbidden not in sent
    if choice == "code":
        assert result["evidence"]["E1"]["path"] == "api.py"
        assert result["evidence"]["E1"]["line"] == 4
    if choice == "simulation":
        facts = payload["evidence"][0]["facts"]
        assert facts["python_syntax_changed"] is True
        assert facts["structural_changes"] == 0
        assert not {"unresolved", "additions", "deletions"} & facts.keys()
        rules = provider.call_args.kwargs["config"]["system_instruction"]
        assert "not observed regressions" in rules and "Do not infer the author's intent" in rules
    assert client.request("POST", endpoint, request)[1]["cached"]
    provider.assert_called_once()


def test_comment_only_python_simulation_never_generates(client, monkeypatch, selected):  # noqa: F811
    snap, _ = selected
    provider = sdk(monkeypatch)
    path = "api.py"
    status, source = client.request("GET", route(f"sources/{snap}?path={path}"))
    assert status == 200
    status, simulation = client.request("POST", route(f"simulations/{snap}"), {
        "path": path, "proposed": source["source"] + "# Explain the example route.\n",
    })
    assert status == 200
    assert simulation["result"]["python_syntax_changed"] is False
    assert simulation["result"]["changes"] == []
    endpoint = route(f"repository-health/{snap}")
    context = {"area": "simulation", "id": simulation["id"]}
    for selection in ({"context": context}, {"topic": "simulation review"}):
        status, reply = client.request("POST", endpoint, {"stage": "semantic", "external": True, **selection})
        assert status == 200 and reply["status"] == "local_only"
        assert "Python syntax tree is unchanged" in reply["notice"]
    provider.assert_not_called()


def test_legacy_simulation_without_structural_evidence_stays_local(client, monkeypatch, selected):  # noqa: F811
    snap, choices = selected
    provider = sdk(monkeypatch)
    focus = choices["simulation"]
    with main.DB.begin() as db:
        row = db.get(Impact, focus["id"])
        row.result = {field: value for field, value in row.result.items() if field != "python_syntax_changed"}
    status, reply = client.request("POST", route(f"repository-health/{snap}"), {
        "stage": "semantic", "external": True, "context": focus,
    })
    assert status == 200 and reply["status"] == "local_only"
    assert "no recorded syntax or dependency change" in reply["notice"]
    provider.assert_not_called()


def test_context_cannot_cross_snapshot_or_lie_about_kind(client, monkeypatch, selected):  # noqa: F811
    snap, choices = selected
    provider = sdk(monkeypatch)
    endpoint = route(f"repository-health/{snap}")
    for focus in ({"area": "simulation", "id": choices["impact"]["id"]},
                  {"area": "incident", "id": "f" * 32},
                  {"area": "workflow", "id": choices["step"]["id"], "component": "invented"},
                  {"area": "architecture", "component": "invented"}):
        assert client.request("POST", endpoint, {"stage": "semantic", "context": focus, "external": True})[0] == 404
    request = {"stage": "semantic", "external": True, "context": choices["code"]}
    assert client.request("POST", endpoint, request | {"context": {**choices["code"], "end": 500}})[0] == 422
    outsider = Client()
    approve_ai(outsider, monkeypatch, developer(outsider, "context-outsider"))
    assert outsider.request("POST", endpoint, request)[0] == 404
    monkeypatch.setattr(github, "metadata", lambda *args: {"private": True})
    assert client.request("POST", endpoint, request)[1]["status"] == "local_only"
    with main.DB.begin() as db:
        repo_id = db.scalar(select(Snapshot.repo_id).where(Snapshot.id == snap))
        db.get(Repository, repo_id).private = 1
    assert client.request("POST", endpoint, request)[0] == 403
    provider.assert_not_called()


def test_context_rejects_fabrication_and_respects_consent_for_reports(client, monkeypatch, selected):  # noqa: F811
    snap, choices = selected
    invalid = OBSERVATION | {"evidence_ids": ["E999"]}
    provider = sdk(monkeypatch, Mock(return_value=SimpleNamespace(text=json.dumps({"observations": [invalid]}))))
    health = route(f"repository-health/{snap}")
    reports = route(f"reports/{snap}")
    request = {"stage": "semantic", "external": True, "context": choices["code"]}
    assert client.request("POST", health, request)[1]["reason"] == "invalid_evidence"
    provider.return_value = SimpleNamespace(text=json.dumps({"observations": [OBSERVATION]}))
    reply = client.request("POST", route(f"assistant/{snap}"), {
        "external": True, "context": choices["code"], "question": "private free-form question",
    })[1]
    assert reply["semantic"]["status"] == "complete"
    assert "private free-form question" not in provider.call_args.kwargs["contents"]
    for include in (False, True):
        status, report = client.request("POST", reports, {"kind": "architecture", "include_ai": include})
        assert status == 200
        item = route(f"report/{report['id']}")
        rows = client.request("GET", item + "?format=json")[1]["sections"]
        assert any(row[0] == "Gemini observations and hypotheses" for row in rows) == include
        assert client.request("GET", item)[1].startswith(b"%PDF-1.4")
    assert client.request("DELETE", route("ai-access"))[0] == 200
    assert client.request("POST", health, request)[1]["status"] == "consent"
    rows = client.request("GET", item + "?format=json")[1]["sections"]
    assert next(row[1] for row in rows if row[0] == "Gemini observations and hypotheses") == [
        "No completed semantic analysis is available in local evidence mode.",
    ]
