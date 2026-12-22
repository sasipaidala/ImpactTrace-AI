"""End-to-end Gemini policy tests use authorized fixture accounts and offline SDK doubles."""
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app import main, services
from app.database import GeminiConsent, GeminiQuota, Repository
from app.engines import repomind
from app.integrations import gemini, github, registries
from app.security import gemini_access as policy
from test_api import Client, PASSWORD, approve_ai, client, route  # noqa: F401
from test_health import OBSERVATION
from test_polyglot import bundle
from test_provider_integrations import SDKError


def developer(browser, address):
    return browser.login("register", {"email": f"{address}@example.test", "name": "Fixture", "password": PASSWORD})["id"]


def snapshot(owner, revision="f" * 40):
    source = {"api.py": 'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/items")\ndef items():\n    return 42\n'}
    with main.DB.begin() as db:
        repo = Repository(user_id=owner, name="Public fixture", origin="github", private=0,
                          url="https://github.com/example/fixture")
        db.add(repo)
        db.flush()
        graph = repomind.analyze(source)
        graph["metrics"] = repomind.graph_metrics(graph)
        graph["workflows"] = services.discover_workflows(graph, source)
        return services.store_snapshot(db, repo.id, source, "main", revision, graph).id


def sdk(monkeypatch, model=None):
    if model is None:
        model = Mock(return_value=SimpleNamespace(text=json.dumps({"observations": [OBSERVATION]}),
                                                  model_version=policy.MODEL))
    monkeypatch.setattr(gemini, "sdk_client", lambda _: (
        SimpleNamespace(models=SimpleNamespace(generate_content=model), close=Mock()),
        SimpleNamespace(GenerateContentConfig=dict),
    ))
    return model


CONSENT = {"version": policy.CONSENT_VERSION, "adult": True, "professional": True, "consent": True}


def test_ai_access_requires_verified_opted_in_developer_and_current_version(client, monkeypatch):  # noqa: F811
    access = route("ai-access")
    assert client.request("GET", access)[0] == 401
    account = developer(client, "consent")
    approve_ai(client, monkeypatch, account, consent=False)
    assert client.request("GET", access)[1]["status"] == "consent"
    for field in ("adult", "professional", "consent"):
        assert client.request("POST", access, CONSENT | {field: False})[0] == 422
    assert client.request("POST", access, CONSENT | {"version": "old"})[0] == 409
    assert client.request("POST", access, CONSENT)[1]["status"] == "ready"
    with main.DB.begin() as db:
        row = db.get(GeminiConsent, account)
        assert row.version == policy.CONSENT_VERSION and row.accepted_at
        row.version = "previous-version"
    assert client.request("GET", access)[1]["status"] == "consent"
    assert client.request("DELETE", access)[1]["consented"] is False
    monkeypatch.setattr(main.config, "GEMINI_APPROVED_ACCOUNT_IDS", set())
    assert client.request("POST", access, CONSENT)[1]["status"] == "restricted"
    client.login("demo")
    assert client.request("GET", access)[1]["status"] == "restricted"


@pytest.mark.parametrize("country", [None, "DE", "IS", "NO", "LI", "CH", "GB", "CN", "XX", "T1", "AU"])
def test_ai_geography_fails_closed(client, monkeypatch, country):  # noqa: F811
    account = developer(client, "geography")
    approve_ai(client, monkeypatch, account)
    client.country = country
    assert client.request("GET", route("ai-access"))[1]["status"] == "region"


def test_backend_only_accepts_country_from_authenticated_proxy(client, monkeypatch):  # noqa: F811
    account = developer(client, "proxy")
    approve_ai(client, monkeypatch, account)
    client.country = None
    country = (b"x-impacttrace-country", b"US")
    client.edge_headers = [country, (b"cf-ipcountry", b"US")]
    assert client.request("GET", route("ai-access"))[1]["status"] == "region"
    monkeypatch.setattr(main.config, "PRODUCTION", True)
    monkeypatch.setattr(main.config, "PAGES_PROXY_SECRET", "p" * 43)
    assert client.request("GET", route("ai-access"))[0] == 403
    proxy = [(b"x-impacttrace-proxy", b"p" * 43), (b"x-impacttrace-client", b"192.0.2.18")]
    client.edge_headers = [*proxy, (b"cf-ipcountry", b"US")]
    assert client.request("GET", route("ai-access"))[1]["status"] == "region"
    client.edge_headers = [*proxy, country, country]
    assert client.request("GET", route("ai-access"))[1]["status"] == "region"
    client.edge_headers = [*proxy, country]
    assert client.request("GET", route("ai-access"))[1]["status"] == "ready"


def test_cache_and_generation_require_live_eligibility_and_shared_account_quota(client, monkeypatch):  # noqa: F811
    account = developer(client, "shared")
    approve_ai(client, monkeypatch, account)
    identifier = snapshot(account)
    provider = sdk(monkeypatch)
    monkeypatch.setattr(github, "metadata", lambda *args: {"private": False})
    health = route(f"repository-health/{identifier}")
    workflow = route(f"workflows/{identifier}")
    assistant = route(f"assistant/{identifier}")
    semantic = {"stage": "semantic", "external": True, "topic": "architecture"}
    assert client.request("POST", health, semantic)[1]["status"] == "complete"
    assert client.request("POST", health, semantic)[1]["cached"]
    assert client.request("POST", assistant, {"question": "Review performance", "external": True})[1]["semantic"]["status"] == "complete"
    assert client.request("POST", workflow, {"external": True})[1]["reason"] == "rate_limit"
    assert provider.call_count == 2
    assert client.request("DELETE", route("ai-access"))[0] == 200
    assert client.request("GET", health)[1]["semantic"] == []
    assert client.request("POST", health, semantic)[1]["status"] == "consent"
    assert client.request("POST", workflow, {"external": True})[1]["status"] == "consent"
    outsider = Client()
    other = developer(outsider, "outsider")
    approve_ai(outsider, monkeypatch, other)
    assert outsider.request("GET", health)[0] == 404
    assert outsider.request("POST", workflow, {"external": True})[0] == 404


@pytest.mark.parametrize("failure, reason", [(429, "rate_limit"), (503, "unavailable"), (504, "timeout"), (None, "invalid_evidence")])
def test_provider_failure_keeps_local_assistant_evidence(client, monkeypatch, failure, reason):  # noqa: F811
    account = developer(client, "fallback")
    approve_ai(client, monkeypatch, account)
    model = Mock(side_effect=SDKError(failure)) if failure else Mock(return_value=SimpleNamespace(text="{}"))
    sdk(monkeypatch, model)
    endpoint = route(f"assistant/{snapshot(account)}")
    data = {"question": "Explain this route."}
    local = client.request("POST", endpoint, data)[1]
    reply = client.request("POST", endpoint, data | {"external": True})[1]
    assert reply["engine"] == "Deterministic" and reply["evidence"] == local["evidence"]
    assert reply["semantic"]["reason"] == reason
    model.assert_called_once()


def test_generation_lease_and_rolling_quota_survive_new_sessions(client, monkeypatch):  # noqa: F811
    account = developer(client, "lease")
    approve_ai(client, monkeypatch, account)
    now = [100_000]
    monkeypatch.setattr(policy, "time", lambda: now[0])
    request = SimpleNamespace(headers={"authorization": f"Bearer {client.token}"},
                              state=SimpleNamespace(impacttrace_country="US"))
    with main.DB() as db:
        permit = policy.Permit(db, SimpleNamespace(id=account), request)

    with permit.attempt(), ThreadPoolExecutor(max_workers=1) as workers:
        event = Event()

        def second_attempt():
            with pytest.raises(gemini.GeminiError) as error, permit.attempt():
                event.set()
            assert error.value.code == "busy"

        workers.submit(second_attempt).result(timeout=5)
        assert not event.is_set()

    with permit.attempt():
        pass
    with main.DB() as db:
        restarted = policy.Permit(db, SimpleNamespace(id=account), request)
        assert len(db.get(GeminiQuota, 1).ledger["attempts"]) == 2
    with pytest.raises(gemini.GeminiError) as error, restarted.attempt():
        pytest.fail("The refreshed process should see the durable account quota.")
    assert error.value.code == "rate_limit"
    now[0] += 61
    with restarted.attempt():
        pass
    with main.DB() as db:
        assert len(db.get(GeminiQuota, 1).ledger["attempts"]) == 3

@pytest.mark.parametrize("windows", ["minute", "day"])
def test_shared_global_budget_rejects_even_a_fresh_account(client, monkeypatch, windows):  # noqa: F811
    account = developer(client, "global-limit")
    approve_ai(client, monkeypatch, account)
    now = 200_000
    monkeypatch.setattr(policy, "time", lambda: now)
    request = SimpleNamespace(headers={"authorization": f"Bearer {client.token}"},
                              state=SimpleNamespace(impacttrace_country="US"))
    with main.DB.begin() as db:
        row = db.get(GeminiQuota, 1)
        if windows == "minute":
            events = [[now - 10, f"other-{number}"] for number in range(6)]
        else:
            events = [[now - 600 - number, None] for number in range(20)]
        row.ledger = {"attempts": events}
        permit = policy.Permit(db, SimpleNamespace(id=account), request)
    with pytest.raises(gemini.GeminiError) as error, permit.attempt():
        pytest.fail("The shared quota must apply before generation.")
    assert error.value.code == "rate_limit"



def test_external_evidence_rechecks_visibility_with_public_operator_credential(client, monkeypatch):  # noqa: F811
    account = developer(client, "public-visibility")
    approve_ai(client, monkeypatch, account)
    original = 'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/items")\ndef items():\n    return 42\n'
    sources = bundle({"api.py": original, "requirements.txt": "fastapi==0.115.14\n"})
    with main.DB.begin() as db:
        repo = Repository(user_id=account, name="Public fixture", origin="github", private=0,
                          url="https://github.com/example/fixture")
        db.add(repo)
        db.flush()
        graph = repomind.analyze(sources)
        graph["metrics"] = repomind.graph_metrics(graph)
        graph["workflows"] = services.discover_workflows(graph, sources)
        identifier = services.store_snapshot(db, repo.id, sources, "main", "a" * 40, graph).id
    token = "public_fixture_token_for_egress"
    monkeypatch.setattr(main.config, "GITHUB_PUBLIC_READS_ENABLED", True)
    monkeypatch.setattr(main.config, "GITHUB_TOKEN", token)
    monkeypatch.setattr(github, "TOKEN_CHECK", {})
    monkeypatch.setattr(main.config, "GEMINI_APPROVED_FILE_HASHES", {sha256(original.encode()).hexdigest()})
    external = sdk(monkeypatch)
    registry = Mock(side_effect=AssertionError("A private repository must not reach the package registry."))
    monkeypatch.setattr(registries, "verify", registry)
    visibility_reads = []

    def github_response(path, credential):
        assert credential == token
        if path.startswith("user/repos?visibility=private"):
            return []
        assert path == "repos/example/fixture"
        visibility_reads.append(path)
        return {"private": True}

    monkeypatch.setattr(github, "api_json", github_response)
    health = route(f"repository-health/{identifier}")
    status, response = client.request("POST", health, {
        "stage": "review", "external": True, "topic": "code explanation", "component": "api.items",
    })
    assert status == 200 and response["status"] == "local_only"
    assert client.request("POST", health, {
        "stage": "package", "external": True, "name": "fastapi", "ecosystem": "PyPI",
    })[0] == 403
    assert client.request("POST", route(f"workflows/{identifier}"), {"external": True})[0] == 403
    assert len(visibility_reads) == 3
    external.assert_not_called()
    registry.assert_not_called()


def test_verified_developer_rollout_preserves_eligibility(client, monkeypatch):  # noqa: F811
    from app.database import User

    access = route("ai-access")
    account = developer(client, "rollout")
    approve_ai(client, monkeypatch, account, consent=False)
    monkeypatch.setattr(main.config, "GEMINI_APPROVED_ACCOUNT_IDS", set())
    assert client.request("GET", access)[1]["status"] == "restricted"
    monkeypatch.setattr(main.config, "GEMINI_ELIGIBLE_DEVELOPERS", True)
    assert client.request("GET", access)[1]["status"] == "consent"
    assert client.request("POST", access, CONSENT)[1]["status"] == "ready"
    country = client.country
    client.country = "DE"
    assert client.request("GET", access)[1]["status"] == "region"
    client.country = country
    with main.DB.begin() as db:
        db.get(User, account).email_verified_at = None
    assert client.request("GET", access)[0] == 401
    client.login("demo")
    assert client.request("GET", access)[1]["status"] == "restricted"
