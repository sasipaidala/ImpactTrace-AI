"""Read a GitHub ref without updating its analyzed snapshot."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from . import github
from .registries import timestamp
from ..security.inputs import redact


def verify(url, ref, analyzed, token, *, private):
    slug = github.slug(url)
    meta = github.metadata(slug, token, allow_private=bool(token))
    if private and not token:
        raise ValueError("Supply a repository-scoped read token.")
    if meta["private"] and not private:
        raise ValueError("The repository is private now. Reconnect it explicitly before verifying.")
    latest = github.commit_id(github.revision(slug, ref, token)["sha"])
    source = f"https://github.com/{slug}"
    response = dict(status="verified", analyzed_revision=analyzed, remote_revision=latest, branch=ref,
                    verified_at=timestamp(), source=source, stages={},
                    repository={"default_branch": meta.get("default_branch"), "visibility": "private" if private else "public",
                                "archived": bool(meta.get("archived")), "pushed_at": meta.get("pushed_at")},
                    relation="identical" if latest == analyzed else "changed", reanalysis_recommended=latest != analyzed)
    paths = {
        "commits": f"commits?sha={quote(latest)}&per_page=5",
        "pull_requests": "pulls?state=open&per_page=5",
        "releases": "releases?per_page=5",
        "tags": "tags?per_page=5",
        "ci": f"commits/{latest}/status?per_page=5",
        "check_runs": f"commits/{latest}/check-runs?per_page=5",
    }
    if latest != analyzed:
        paths["changes"] = f"compare/{github.commit_id(analyzed)}...{latest}?per_page=5"

    def retrieve(path):
        try:
            return github.endpoint(slug, path, token)
        except (github.GitHubError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=3) as workers:
        values = list(workers.map(retrieve, paths.values()))
    for key, value in zip(paths, values, strict=True):
        response["stages"][key] = "verified" if value is not None else "unavailable"
        if value is None:
            continue
        if key == "changes":
            relation = value.get("status")
            if relation in {"ahead", "behind", "diverged", "identical"}:
                response["relation"] = relation
            response["changes"] = {"ahead_by": value.get("ahead_by"), "behind_by": value.get("behind_by"),
                                   "files": [redact(str(item.get("filename", ""))[:300]) for item in value.get("files", [])[:20]]}
        elif key == "ci":
            response[key] = {name: value.get(name) for name in ("state", "total_count")}
        elif key == "check_runs":
            response[key] = [{"name": redact(str(item.get("name", ""))[:120]), "status": item.get("status"),
                              "conclusion": item.get("conclusion")} for item in value.get("check_runs", [])[:5]]
        elif key == "commits":
            response[key] = [{"sha": github.commit_id(item["sha"]),
                              "message": redact(item["commit"]["message"].split("\n", 1)[0][:200]),
                              "timestamp": item["commit"]["committer"]["date"]} for item in value[:5]]
        else:
            fields = {"pull_requests": ("number", "title"), "releases": ("tag_name", "published_at"),
                      "tags": ("name",)}[key]
            response[key] = [{name: redact(item[name][:200]) if isinstance(item.get(name), str) else item.get(name)
                              for name in fields} for item in value[:5]]
    return response
