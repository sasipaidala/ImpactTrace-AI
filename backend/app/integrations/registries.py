"""Bounded reads from public registries and OSV. No project resolvers are invoked."""
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from time import monotonic
from urllib.parse import quote

import httpx

from .manifests import EXACT, MAVEN, NATIVE_INPUTS, dependencies, safe_xml

MAX_PACKAGES = 200
INPUTS = {"package.json", "package-lock.json", "requirements.txt"} | NATIVE_INPUTS
NPM = re.compile(r"(?:@[a-z0-9][a-z0-9_.-]{0,79}/)?[a-z0-9][a-z0-9_.-]{0,99}")
PYPI = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}")
VERSION = re.compile(r"[0-9][a-zA-Z0-9.+!-]{0,49}")
SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
RANGE = re.compile(r"[0-9a-zA-Z.+!*^~<>=|, -]{1,100}")


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def manifest_inventory(manifests):
    rows = {}

    def add(ecosystem, name, declared=None, resolved=None, scope=None, pinned=None):
        key = ecosystem, name, scope
        if len(rows) < MAX_PACKAGES or key in rows:
            rows[key] = dict(ecosystem=ecosystem, name=name, declared=declared, resolved=resolved,
                             manifest=scope, pinned=pinned)

    def mapping(path):
        try:
            value = json.loads(manifests.get(path, "{}"))
            return value if isinstance(value, dict) else {}
        except (ValueError, RecursionError):
            return {}

    def npm_inventory(path):
        packages = mapping(path.removesuffix("package.json") + "package-lock.json").get("packages")
        packages = packages if isinstance(packages, dict) else {}
        package = mapping(path)
        root = packages.get("")
        root = root if isinstance(root, dict) else {}
        for field in ("dependencies", "optionalDependencies", "devDependencies", "peerDependencies"):
            items = package.get(field)
            if not isinstance(items, dict):
                continue
            for name, declared in items.items():
                if not NPM.fullmatch(name) or ("npm", name, path) in rows:
                    continue
                locked_group = root.get(field)
                locked = packages.get("node_modules/" + name) if isinstance(locked_group, dict) and (
                    locked_group.get(name) == declared
                ) else None
                version = locked.get("version") if isinstance(locked, dict) and not locked.get("link") else None
                valid = isinstance(declared, str) and bool(RANGE.fullmatch(declared))
                add("npm", name, declared if valid else None,
                    version if valid and isinstance(version, str) and VERSION.fullmatch(version) else None,
                    path)

    def python_inventory(path):
        for raw in manifests[path].splitlines():
            line, conditional, _ = raw.split("#", 1)[0].partition(";")
            line = line.strip()
            match = re.fullmatch(r"([a-zA-Z0-9_.-]+)(?:\[[a-zA-Z0-9_,.-]+\])?\s*([=<>!~][0-9a-zA-Z.+!*<>=~, -]*)?", line)
            if not match or not PYPI.fullmatch(match[1]):
                continue
            spec = match[2]
            if spec and not RANGE.fullmatch(spec):
                continue
            pin = spec[2:] if spec and spec.startswith("==") and VERSION.fullmatch(spec[2:]) else None
            add("PyPI", normalized(match[1]), spec, None, path, None if conditional else pin)
            if conditional and (row := rows.get(("PyPI", normalized(match[1]), path))):
                row["conditional"] = True

    for path in sorted(manifests):
        basename = path.rsplit("/", 1)[-1]
        if basename == "package.json":
            npm_inventory(path)
        elif basename == "requirements.txt":
            python_inventory(path)
        if basename not in NATIVE_INPUTS:
            continue
        for ecosystem, name, version in dependencies(basename, manifests[path]):
            # Build scripts and POM properties can alter resolution. Only store
            # literal exact versions as declaration pins for public OSV lookup.
            pin = version if ecosystem == "Maven" and version and EXACT.fullmatch(version) and not (
                version.endswith(("-SNAPSHOT", "+")) or version.lower() in {"latest", "release"}
            ) else None
            declared = version if isinstance(version, str) and len(version) <= 100 else None
            key = (ecosystem, name, path)
            if key in rows and rows[key]["declared"] != declared:
                declared, pin = None, None
            add(ecosystem, name, declared, scope=path, pinned=pin)
    confirmed = defaultdict(set)
    for row in rows.values():
        if row["ecosystem"] == "Maven":
            confirmed[row["name"]].add(row["pinned"])
    for row in rows.values():
        if row["ecosystem"] == "Maven" and len(confirmed[row["name"]]) > 1:
            row["pinned"] = None
    return sorted(rows.values(), key=lambda row: (row["ecosystem"], row["name"], row["manifest"]))


def timestamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def read_bytes(client, method, url, *, body=None):
    deadline = monotonic() + 10
    with client.stream(method, url, json=body) as response:
        response.raise_for_status()
        data = bytearray()
        for part in response.iter_bytes(chunk_size=16384):
            data.extend(part)
            if monotonic() > deadline or len(data) > 2 * 1024 * 1024:
                raise ValueError("Provider response limit exceeded.")
        return bytes(data)


def read_json(client, method, url, *, body=None):
    result = json.loads(read_bytes(client, method, url, body=body))
    if not isinstance(result, dict):
        raise ValueError("Unexpected provider response.")
    return result


def latest(client, ecosystem, name):
    if ecosystem == "npm" and NPM.fullmatch(name):
        url = "https://registry.npmjs.org/" + quote(name, safe="") + "/latest"
    elif ecosystem == "PyPI" and PYPI.fullmatch(name):
        url = "https://pypi.org/pypi/" + quote(name, safe="") + "/json"
    elif ecosystem == "Maven" and len(name) <= 200 and MAVEN.fullmatch(name):
        group, artifact = name.split(":")
        url = "https://repo.maven.apache.org/maven2/" + group.replace(".", "/") + "/" + artifact + "/maven-metadata.xml"
        root = safe_xml(read_bytes(client, "GET", url).decode("utf-8"))
        version = root.findtext("./versioning/release")
        if root.tag != "metadata" or root.findtext("artifactId") != artifact or root.findtext("groupId") != group:
            raise ValueError("Maven metadata identity mismatch.")
        if not version or not EXACT.fullmatch(version) or version.endswith("-SNAPSHOT"):
            raise ValueError("Maven Central release metadata is unavailable.")
        return dict(latest=version, source=url, verified_at=timestamp(), deprecated=None, runtime_constraint=None)
    else:
        raise ValueError("Unsupported package.")
    data = read_json(client, "GET", url)
    info = data if ecosystem == "npm" else data["info"]
    version = info["version"]
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Registry version is unavailable.")
    warning = info.get("deprecated")
    python = info.get("requires_python")
    runtime = info.get("engines")
    node = runtime.get("node") if isinstance(runtime, dict) else None
    constraint = python if ecosystem == "PyPI" else node
    return dict(latest=version, source=url, verified_at=timestamp(), deprecated=bool(warning),
                runtime_constraint=constraint if isinstance(constraint, str) and RANGE.fullmatch(constraint) else None)


def advisories(client, ecosystem, name, version):
    url = "https://api.osv.dev/v1/query"
    result = read_json(client, "POST", url, body={"version": version, "package": {"name": name, "ecosystem": ecosystem}})
    if result.get("next_page_token"):
        state = "partial"
    else:
        state = "verified"
    rows = result.get("vulns", [])
    if not isinstance(rows, list):
        raise ValueError("Unexpected advisory response.")
    if len(rows) > 20:
        state = "partial"
    matched = []
    for item in rows[:20]:
        if item.get("withdrawn"):
            continue
        if not isinstance(item.get("id"), str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", item["id"]):
            raise ValueError("Invalid advisory identifier.")
        ranges = []
        for affected in item.get("affected", []):
            package = affected.get("package", {})
            if package.get("name") != name or package.get("ecosystem") != ecosystem:
                continue
            for entry in affected.get("ranges", [])[:10]:
                if entry.get("type") not in {"ECOSYSTEM", "SEMVER"}:
                    continue
                ranges.extend({key: value for key, value in event.items()
                               if key in {"introduced", "fixed", "last_affected", "limit"}
                               and isinstance(value, str) and VERSION.fullmatch(value)}
                              for event in entry.get("events", [])[:10])
        scores = [row["score"] for row in item.get("severity", []) if isinstance(row.get("score"), str)
                  and re.fullmatch(r"CVSS:[a-zA-Z0-9:./-]{1,120}", row["score"])]
        matched.append(dict(id=item["id"], ranges=ranges, severity=scores[:3],
                            fixed=sorted({row["fixed"] for row in ranges if "fixed" in row}),
                            source="https://osv.dev/vulnerability/" + item["id"]))
    return dict(status=state, observations=matched, verified_at=timestamp(), source=url)


def verify(row):
    """Only an exact manifest version is sent to OSV. This never infers an installation."""
    ecosystem, name = row["ecosystem"], row["name"]
    exact = row["resolved"] or row["pinned"]
    result = {"advisory": {"status": "unresolved" if not exact else "unavailable"}}
    with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:
        try:
            result["registry"] = latest(client, ecosystem, name)
            current = result["registry"]["latest"]
            if exact and SEMVER.fullmatch(exact) and SEMVER.fullmatch(current):
                old, new = (tuple(map(int, val.split("."))) for val in (exact, current))
                result["update"] = "major" if new > old and new[0] > old[0] else "available" if new > old else "none"
            else:
                result["update"] = "unknown"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            result["registry"] = {"status": "unavailable"}
        if exact:
            try:
                result["advisory"] = advisories(client, ecosystem, name, exact)
            except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
                pass
    return result
