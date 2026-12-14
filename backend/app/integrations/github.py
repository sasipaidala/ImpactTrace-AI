import json
import re
from time import monotonic, time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .. import config
from .transport import failure_kind

SLUG = re.compile(r"^https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})/?$")
SHA = re.compile(r"^[0-9a-f]{40}$")
API = "https://api.github.com"


class GitHubError(Exception):
    def __init__(self, status, message, retry_after=None, *, kind=None, upstream_status=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after
        self.kind = kind
        self.upstream_status = upstream_status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect)


def slug(url):
    match = SLUG.fullmatch(url)
    if not match or match[2].removesuffix(".git") in {"", ".", ".."}:
        raise ValueError("Use a repository URL in the form https://github.com/owner/repository.")
    return f"{match[1]}/{match[2].removesuffix('.git')}"


def allow_destination(url, hostname):
    if any(ord(char) <= 32 or ord(char) == 127 for char in url) or "\\" in url:
        raise ValueError("GitHub supplied an unsupported download URL.")
    fields = urlsplit(url)
    if fields.scheme != "https" or fields.netloc != hostname or fields.fragment:
        raise ValueError("GitHub supplied an unsupported download host.")
    return fields


def get(url, token=None, cap=10 * 1024 * 1024, host="api.github.com", redirect_archive=False):
    allow_destination(url, host)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ImpactTrace-AI"}
    if host == "api.github.com":
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    try:
        deadline = monotonic() + 25
        with OPENER.open(Request(url, headers=headers), timeout=15) as response:
            data = bytearray()
            while len(data) <= cap:
                if monotonic() >= deadline:
                    raise TimeoutError
                block = response.read1(min(64 * 1024, cap + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
    except HTTPError as error:
        if redirect_archive and error.code in {301, 302, 303, 307, 308}:
            target = error.headers.get("Location", "")
            error.close()
            fields = allow_destination(target, "codeload.github.com")
            _, _, owner, repo, _, sha = urlsplit(url).path.split("/")
            parts = fields.path.strip("/").split("/")
            if (len(parts) != 4 or [part.casefold() for part in parts[:2]] != [owner.casefold(), repo.casefold()]
                    or parts[2] not in {"zip", "legacy.zip"} or parts[3] != sha):
                raise ValueError("GitHub supplied an unsupported archive path.") from None
            return get(target, cap=cap, host="codeload.github.com")
        error.close()
        if error.code == 429 or (
            error.code == 403 and (error.headers.get("X-RateLimit-Remaining") == "0" or error.headers.get("Retry-After"))
        ):
            delay = error.headers.get("Retry-After", "")
            reset = error.headers.get("X-RateLimit-Reset", "")
            seconds = int(delay) if delay.isdecimal() else (int(int(reset) - time()) if reset.isdecimal() else 60)
            seconds = max(1, min(seconds, 3600))
            raise GitHubError(429, f"GitHub rate limit reached. Retry in {seconds} seconds.",
                              retry_after=seconds, kind="rate_limit", upstream_status=error.code) from None
        if error.code == 401:
            raise GitHubError(403, "GitHub rejected the access token. Check its validity.",
                              kind="authentication", upstream_status=401) from None
        if error.code == 403:
            raise GitHubError(403, "GitHub denied this read. Check repository permissions and organization access.",
                              kind="authorization", upstream_status=403) from None
        if error.code == 404:
            raise GitHubError(404, "GitHub could not find or authorize that repository or revision.",
                              kind="missing_or_forbidden", upstream_status=404) from None
        if error.code == 409:
            raise GitHubError(422, "GitHub could not retrieve data from this repository. It may be empty.",
                              kind="repository_conflict", upstream_status=409) from None
        raise GitHubError(502, f"GitHub returned HTTP {error.code}. Try again later.",
                          kind="unavailable", upstream_status=error.code) from None
    except (OSError, URLError) as error:
        kind = failure_kind(error)
        if kind == "timeout":
            raise GitHubError(504, "GitHub did not respond in time. Try again later.", kind=kind) from None
        raise GitHubError(503, "Could not reach GitHub. Check network access and try again.", kind=kind) from None
    if len(data) > cap:
        raise ValueError("GitHub response exceeds the configured size limit.")
    return bytes(data)


def api_json(path, token=None):
    try:
        return json.loads(get(f"{API}/{path.lstrip('/')}", token))
    except (UnicodeError, json.JSONDecodeError):
        raise GitHubError(502, "GitHub returned an unreadable response. Try again later.") from None


def endpoint(repo, path, token=None):
    return api_json(f"repos/{repo}/{path.lstrip('/')}", token)


def credentials(value):
    token = (value or "").strip()
    if token and not re.fullmatch(r"[A-Za-z0-9_]{16,500}", token):
        raise ValueError("The repository token format is invalid.")
    return token or None


def metadata(repo, token, *, allow_private=False):
    result = api_json(f"repos/{repo}", token)
    if result["private"] and not allow_private:
        raise GitHubError(403, "Supply your repository-scoped read token for this private repository.")
    return result


def repository(url, revision="", token=None, *, allow_private=False):
    repo = slug(url)
    meta = metadata(repo, token, allow_private=allow_private)
    ref = revision or meta["default_branch"]
    if len(ref) > 250 or any(ord(char) < 32 for char in ref):
        raise ValueError("Invalid Git reference.")
    commits = endpoint(repo, f"commits?sha={quote(ref, safe='')}&per_page=12", token)
    if not commits:
        raise ValueError("This repository has no commits.")
    current = commit_id(commits[0]["sha"])
    branches = endpoint(repo, "branches?per_page=100", token)
    history = [
        {"sha": commit_id(item["sha"]), "message": item["commit"]["message"].split("\n", 1)[0][:200],
         "timestamp": item["commit"]["committer"]["date"], "files": []}
        for item in commits
    ]
    return {
        "name": meta["full_name"], "url": f"https://github.com/{repo}", "private": bool(meta["private"]),
        "branch": ref, "revision": current, "branches": [item["name"] for item in branches], "commits": history,
    }


def archive(repo, sha, token=None):
    return get(f"{API}/repos/{repo}/zipball/{commit_id(sha)}", token, cap=config.MAX_UPLOAD, redirect_archive=True)


def commit_id(sha):
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise ValueError("GitHub did not return a valid commit identifier.")
    return sha


def revision(repo, ref, token=None):
    if not ref or ref in {".", ".."} or len(ref) > 250 or any(ord(char) < 32 for char in ref):
        raise ValueError("A valid Git branch, tag or commit is required.")
    return endpoint(repo, f"commits/{quote(ref, safe='')}", token)


def change_info(repo, mode, base, head, number, token):
    from ..security.inputs import redact

    if mode == "pull-request":
        try:
            item = endpoint(repo, f"pulls/{number}", token)
        except GitHubError as error:
            if error.upstream_status == 404:
                raise GitHubError(404, "GitHub could not find or authorize this pull request. Check its number, base repository, "
                                      "and the read token's pull request access.",
                                  kind="pull_request_missing_or_forbidden", upstream_status=404) from None
            raise
        base_repo = item["base"].get("repo")
        if base_repo and slug(base_repo["html_url"]).casefold() != repo.casefold():
            raise ValueError("The pull request base does not match the connected repository.")
        base, head = commit_id(item["base"]["sha"]), commit_id(item["head"]["sha"])
        head_repo = item["head"]["repo"]
        if not head_repo:
            raise ValueError("The pull request head repository is unavailable.")
        head_repo = slug(head_repo["html_url"])
        head_ref = head if head_repo.casefold() == repo.casefold() else f"{head_repo.split('/')[0]}:{head}"
        try:
            comparison = endpoint(repo, f"compare/{base}...{head_ref}", token)
        except GitHubError as error:
            if error.upstream_status == 404:
                raise GitHubError(404, "GitHub found the pull request but could not compare its pinned revisions. "
                                      "Check that the head repository and commit remain accessible.",
                                  kind="pull_request_comparison_unavailable", upstream_status=404) from None
            raise
        merge_base = commit_id(comparison.get("merge_base_commit", {}).get("sha", base))
        files = endpoint(repo, f"pulls/{number}/files?per_page=100", token)
        return {
            "title": redact(item["title"]), "author": item["user"]["login"], "base": base, "head": head,
            "merge_base": merge_base, "head_repo": head_repo, "base_branch": item["base"]["ref"],
            "head_branch": item["head"]["ref"], "additions": item["additions"], "deletions": item["deletions"],
            "files": files, "incomplete": item["changed_files"] > len(files),
        }
    if mode == "commit":
        target = revision(repo, head, token)
        parents = target.get("parents") or []
        if not parents:
            raise ValueError("Use a source snapshot to analyze an initial commit.")
        base, head = commit_id(parents[0]["sha"]), commit_id(target["sha"])
        return {"title": f"Commit {head[:8]}", "base": base, "head": head, "head_repo": repo,
                "files": target.get("files", []), "incomplete": len(target.get("files", [])) >= 300}
    base = commit_id(revision(repo, base, token)["sha"])
    head = commit_id(revision(repo, head, token)["sha"])
    diff = endpoint(repo, f"compare/{base}...{head}", token)
    return {"title": f"Compare {base[:8]} to {head[:8]}", "base": base, "head": head, "head_repo": repo,
            "files": diff.get("files", []), "incomplete": len(diff.get("files", [])) >= 300}
