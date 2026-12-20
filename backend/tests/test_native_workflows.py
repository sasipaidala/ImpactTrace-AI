"""Application-level native imports with controlled GitHub response fixtures."""
import pytest

from app.integrations import github
from test_api import PASSWORD, archive, client, route, wait_for_job  # noqa: F401
from test_native import C, CPP, JAVA

SHA = "c" * 40
URL = "https://github.com/example/native-fixture"


@pytest.mark.parametrize("files,language,component,path,add", [
    (JAVA, "Java", "Java:demo.Api#run(int)", "src/Api.java", "\nclass Extra {}\n"),
    (C, "C", "C:add(int)", "src/math.c", "\nint extra(void) { return 2; }\n"),
    (CPP, "C++", "C++:shop::score(int)", "app/cart.cc", "\nint extra() { return 2; }\n"),
])
def test_native_github_import_through_application(client, monkeypatch, files, language, component, path, add):  # noqa: F811
    def public_repository(*args, **kwargs):
        return {"name": "native-fixture", "url": URL, "private": False, "branch": "main", "revision": SHA,
                "branches": ["main"], "commits": []}

    monkeypatch.setattr(github, "repository", public_repository)
    monkeypatch.setattr(github, "public_archive", lambda *_: archive({f"archive-root/{name}": text for name, text in files.items()}))
    client.login("register", {"email": "native@example.test", "name": "Native import", "password": PASSWORD})
    status, repo = client.request("POST", route("repositories/github"), {"url": URL})
    assert status == 200
    snap = wait_for_job(client, repo["job"]["id"])
    status, graph = client.request("GET", route("architecture/" + snap))
    assert status == 200 and graph["snapshot"]["revision"] == SHA and graph["coverage"]["languages"][language]
    assert any(row["id"] == component and row["path"] == path for row in graph["nodes"])
    assert client.request("GET", route("sources/" + snap) + "?path=" + path)[1]["url"].endswith(f"/blob/{SHA}/{path}")
    assert client.request("POST", route("impacts/" + snap), {"component": component})[0] == 200
    status, changed = client.request("POST", route("simulations/" + snap), {"path": path, "proposed": files[path] + add})
    assert status == 200 and changed["result"]["diff"]
    assert client.request("GET", route("repository-health/" + snap))[1]["static"]["coverage"] == graph["coverage"]
    report = client.request("POST", route("reports/" + snap), {"kind": "combined"})[1]["id"]
    assert client.request("GET", route("report/" + report))[1].startswith(b"%PDF-")
    assert client.request("POST", route("assistant/" + snap), {"question": "Explain " + component})[1]["evidence"]
    assert client.request("GET", route("architecture/" + snap))[1] == graph


def test_pull_request_lookup_and_comparison_failures_are_distinct(monkeypatch):
    def upstream_missing(*args):
        raise github.GitHubError(404, "provider missing", upstream_status=404)

    monkeypatch.setattr(github, "endpoint", upstream_missing)
    with pytest.raises(github.GitHubError) as missing:
        github.change_info("example/native-fixture", "pull-request", "", "", 190, None)
    assert missing.value.kind == "pull_request_missing_or_forbidden"

    def missing_comparison(project, path, token):
        if path == "pulls/190":
            return {"base": {"sha": "1" * 40, "repo": {"html_url": URL}}, "head": {
                "sha": "2" * 40, "repo": {"html_url": "https://github.com/contributor/native-fixture"}}}
        assert path == f"compare/{'1' * 40}...contributor:{'2' * 40}"
        return upstream_missing()

    monkeypatch.setattr(github, "endpoint", missing_comparison)
    with pytest.raises(github.GitHubError) as unreachable:
        github.change_info("example/native-fixture", "pull-request", "", "", 190, None)
    assert unreachable.value.kind == "pull_request_comparison_unavailable"
