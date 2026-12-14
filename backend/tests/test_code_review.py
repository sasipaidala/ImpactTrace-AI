"""Review gating, generated output validation and immutable handoff evidence."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app import demo, main
from app.integrations import code_review, gemini
from test_api import PASSWORD, archive, client, route, wait_for_job  # noqa: F401

REVIEW = {
    "status": "hypothesis", "explanation": "The synthetic discount is truncated too early.",
    "recommendation": "Keep the discount fractional until the total is rounded.",
    "expected_benefit": "Fractional discounts are represented correctly.",
    "side_effects": "Rounding expectations must be checked.",
    "verification": ["Verify zero and fractional discounts."], "evidence_id": "E1",
    "replacement": "def discounted_total(items: list[int], discount: float) -> int:\n    return round(sum(items) * (1 - validate_discount(discount)))",
}


def enable(monkeypatch):
    monkeypatch.setattr(main.config, "AI", True)
    monkeypatch.setattr(main.config, "GEMINI_SEMANTIC_VERIFIED", True)
    monkeypatch.setattr(main.config, "GEMINI_API_KEY", "fixture-not-real")
    model = Mock(return_value=SimpleNamespace(text=json.dumps(REVIEW), model_version="gemini-3.8-flash"))
    monkeypatch.setattr(gemini, "BUDGET", gemini.GenerationBudget())
    monkeypatch.setattr(gemini, "sdk_client", lambda _: (
        SimpleNamespace(models=SimpleNamespace(generate_content=model), close=Mock()),
        SimpleNamespace(GenerateContentConfig=dict),
    ))
    return model


def test_synthetic_review_is_cited_and_proposal_stays_in_working_copy(client, monkeypatch):  # noqa: F811
    provider = enable(monkeypatch)
    original = demo.sources()
    client.login("register", {"email": "review@example.test", "name": "Review fixture", "password": PASSWORD})
    status, repo = client.upload(route("repositories/upload"), "fixture.zip", archive(original))
    assert status == 200
    snap = wait_for_job(client, repo["job"]["id"])
    path = "store/pricing.py"
    payload = {"stage": "review", "topic": "potential bugs", "component": "store.pricing.discounted_total"}
    endpoint = route("repository-health/" + snap)
    assert client.request("POST", endpoint, payload)[0] == 403
    status, result = client.request("POST", endpoint, {**payload, "external": True})
    assert status == 200 and result["status"] == "complete"
    sent = provider.call_args.kwargs["contents"]
    assert path not in sent and "from .validation" not in sent and "return subtotal" in sent
    assert result["evidence"]["path"] == path and result["review"]["evidence_id"] == "E1"
    assert result["proposed_source"].startswith("from .validation")
    assert "return round" in result["proposed_source"]
    status, proposed = client.request("POST", route("simulations/" + snap), {
        "path": path, "proposed": result["proposed_source"],
    })
    assert status == 200 and proposed["result"]["diff"]
    assert client.request("GET", route("sources/" + snap) + "?path=" + path)[1]["source"] == original[path]
    provider.assert_called_once()


def test_review_blocks_unapproved_private_source_and_demo_egress(client, monkeypatch):  # noqa: F811
    provider = enable(monkeypatch)
    client.login("register", {"email": "protected@example.test", "name": "Review fixture", "password": PASSWORD})
    files = demo.sources()
    files["store/pricing.py"] += "\n# private variation\n"
    status, repo = client.upload(route("repositories/upload"), "private.zip", archive(files))
    assert status == 200
    snap = wait_for_job(client, repo["job"]["id"])
    payload = {"stage": "review", "topic": "potential bugs", "component": "store.pricing.discounted_total", "external": True}
    assert client.request("POST", route("repository-health/" + snap), payload)[1]["status"] == "local_only"
    client.login("demo")
    demo_snap = client.request("GET", route("repositories"))[1][0]["snapshots"][0]["id"]
    assert client.request("POST", route("repository-health/" + demo_snap), payload)[0] == 403
    answer = client.request("POST", route("assistant/" + demo_snap), {"question": "Explain pricing", "external": True})[1]
    assert answer["engine"] == "Deterministic"
    provider.assert_not_called()


@pytest.mark.parametrize("overrides", [{"evidence_id": "E99"}, {"replacement": "x = 'a'\x00"},
                                       {"verification": [" "]}])
def test_review_rejects_invalid_provider_outputs(overrides):
    with pytest.raises(gemini.GeminiError, match="invalid code review"):
        code_review.parse_review(json.dumps({**REVIEW, **overrides}))
