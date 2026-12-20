import json
import logging
import re
from collections import OrderedDict
from copy import deepcopy
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from math import ceil
from threading import Lock
from time import monotonic, time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .. import config
from .transport import failure_kind

SLUG = re.compile(r"^https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})/?$")
SHA = re.compile(r"^[0-9a-f]{40}$")
API = "https://api.github.com"
LOGGER = logging.getLogger("uvicorn.error.impacttrace")
COOLDOWNS = OrderedDict()
PUBLIC_REFS = OrderedDict()
CACHE_LOCK = Lock()
TOKEN_CHECK_LOCK = Lock()
TOKEN_CHECK = OrderedDict()
REF_TTL = 30
CACHE_SIZE = 128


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


def public_token():
    """Return the operator credential for explicitly public operations only."""
    if not config.GITHUB_PUBLIC_READS_ENABLED:
        return None
    token = config.GITHUB_TOKEN
    if not re.fullmatch(r"[A-Za-z0-9_]{16,500}", token):
        raise GitHubError(503, "The server's GitHub access token is misconfigured.", kind="application_authentication")
    fingerprint = sha256(token.encode()).digest()
    with TOKEN_CHECK_LOCK:
        if TOKEN_CHECK.get(fingerprint, 0) <= monotonic():
            private = api_json("user/repos?visibility=private&affiliation=owner,collaborator,organization_member&per_page=1", token)
            if private != []:
                raise GitHubError(503, "The server's GitHub token must have public-only repository access.",
                                  kind="application_permissions")
            TOKEN_CHECK.clear()
            TOKEN_CHECK[fingerprint] = monotonic() + 300
    return token


def http_time(value):
    try:
        parsed = parsedate_to_datetime(value)
        return parsed.timestamp() if parsed.tzinfo is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def rate_delay(headers, primary):
    provider_now = http_time(headers.get("Date", "")) or time()
    retry = headers.get("Retry-After", "")
    delay = int(retry) if retry.isascii() and retry.isdecimal() and len(retry) <= 10 else 0
    if not delay:
        retry_time = http_time(retry)
        delay = ceil(retry_time - provider_now) if retry_time is not None else 0
    if primary:
        reset = headers.get("X-RateLimit-Reset", "")
        if reset.isascii() and reset.isdecimal() and len(reset) <= 10:
            delay = max(delay, ceil(int(reset) - provider_now))
    return delay if delay > 0 else 60


def rate_error(bucket, seconds, upstream_status=None):
    detail = ("GitHub's API quota is exhausted." if bucket == "primary"
              else "GitHub temporarily throttled these requests.")
    retry_at = datetime.fromtimestamp(time() + seconds, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    return GitHubError(429, f"{detail} Retry after {retry_at}.", retry_after=seconds,
                       kind="rate_limit", upstream_status=upstream_status)


def limited(scope):
    with CACHE_LOCK:
        record = COOLDOWNS.get(scope)
        if record:
            deadline, bucket = record
            seconds = ceil(deadline - monotonic())
            if seconds > 0:
                raise rate_error(bucket, seconds)
            COOLDOWNS.pop(scope, None)


def store(cache, key, value):
    # Callers serialize updates with CACHE_LOCK.
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > CACHE_SIZE:
        cache.popitem(last=False)


def get(url, token=None, cap=10 * 1024 * 1024, host="api.github.com", redirect_archive=False):
    allow_destination(url, host)
    scope = (host, sha256(token.encode()).digest() if token and host == "api.github.com" else None)
    limited(scope)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ImpactTrace-AI"}
    if host == "api.github.com":
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    try:
        deadline = monotonic() + 25
        with OPENER.open(Request(url, headers=headers), timeout=15) as response:
            if (config.PRODUCTION and config.GITHUB_PUBLIC_READS_ENABLED and host == "api.github.com"
                    and token and token == config.GITHUB_TOKEN):
                limit = response.headers.get("X-RateLimit-Limit", "")
                remaining = response.headers.get("X-RateLimit-Remaining", "")
                if re.fullmatch(r"[0-9]{1,9}", limit) and re.fullmatch(r"[0-9]{1,9}", remaining):
                    LOGGER.info("GitHub authenticated read (core limit %s, remaining %s)", limit, remaining)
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
        primary = error.headers.get("X-RateLimit-Remaining") == "0"
        retry = error.headers.get("Retry-After")
        throttled = False
        try:
            if error.code == 403 and not primary and not retry and error.fp is not None:
                try:
                    explanation = error.read(4096).lower()
                    throttled = b"secondary rate limit" in explanation or b"abuse detection" in explanation
                except OSError:
                    pass
        finally:
            error.close()
        if error.code == 429 or (error.code == 403 and (primary or retry or throttled)):
            bucket = "primary" if primary else "secondary"
            seconds = rate_delay(error.headers, primary)
            with CACHE_LOCK:
                deadline = monotonic() + seconds
                prior = COOLDOWNS.get(scope)
                if prior and prior[0] > deadline:
                    deadline, bucket = prior
                store(COOLDOWNS, scope, (deadline, bucket))
                seconds = max(1, ceil(deadline - monotonic()))
            raise rate_error(bucket, seconds, error.code) from None
        if error.code == 401:
            if token and token == config.GITHUB_TOKEN:
                raise GitHubError(503, "GitHub rejected the server's access token. Contact the service operator.",
                                  kind="application_authentication", upstream_status=401) from None
            raise GitHubError(403, "GitHub rejected the access token. It may be expired or revoked.",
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
    # Recheck public visibility before serving cached ref metadata. Request-scoped
    # token results and private repository data never enter this shared cache.
    explicit = token is not None
    token = token if explicit else public_token()
    meta = metadata(repo, token, allow_private=explicit and allow_private)
    ref = revision or meta["default_branch"]
    if len(ref) > 250 or any(ord(char) < 32 for char in ref):
        raise ValueError("Invalid Git reference.")
    key = (repo, ref)
    if not explicit:
        with CACHE_LOCK:
            cached = PUBLIC_REFS.get(key)
            if cached and cached[0] > monotonic():
                return deepcopy(cached[1])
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
    result = {
        "name": meta["full_name"], "url": f"https://github.com/{repo}", "private": bool(meta["private"]),
        "branch": ref, "revision": current, "branches": [item["name"] for item in branches], "commits": history,
    }
    if not explicit:
        with CACHE_LOCK:
            store(PUBLIC_REFS, key, (monotonic() + REF_TTL, deepcopy(result)))
    return result


def archive(repo, sha, token=None):
    return get(f"{API}/repos/{repo}/zipball/{commit_id(sha)}", token, cap=config.MAX_UPLOAD, redirect_archive=True)


def public_archive(repo, sha):
    # codeload serves the immutable public archive without an API redirect or
    # a bearer token. If the repository becomes private, this download fails.
    return get(f"https://codeload.github.com/{repo}/zip/{commit_id(sha)}",
               cap=config.MAX_UPLOAD, host="codeload.github.com")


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
