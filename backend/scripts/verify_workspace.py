"""Run Phase 8 HTTP smoke checks with a disposable or explicitly selected database."""

import argparse
import io
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

import httpx
import uvicorn

from app import config
from app.integrations import gemini, github
from scripts.check_postgres import neon_check

BACKEND = Path(__file__).resolve().parents[1]
FIXTURE = BACKEND / "app" / "demo"
PREFIX = "/api/v1/"


class VerificationError(Exception):
    pass


def require(condition, description):
    if not condition:
        raise VerificationError(description)


def request(client, method, route, *, status=200, **kwargs):
    response = client.request(method, PREFIX + route, **kwargs)
    require(response.status_code == status,
            f"{method} {route.split('/')[0]} returned HTTP {response.status_code}; expected {status}.")
    return response


def session(client, action, account=None):
    reply = request(client, "POST", f"auth/{action}", json=account).json()
    client.headers["Authorization"] = "Bearer " + reply["access_token"]
    return reply["user"]["id"]


def serve():
    from app.database import engine

    server = uvicorn.Server(uvicorn.Config(sys.argv[3], host="127.0.0.1", port=int(sys.argv[1]),
                                          lifespan=sys.argv[2], access_log=False))

    def stop_when_parent_closes():
        sys.stdin.buffer.read(1)
        server.should_exit = True

    Thread(target=stop_when_parent_closes, daemon=True).start()
    try:
        server.run()
    finally:
        engine.dispose()


@contextmanager
def api_server(base_url, port, environment, *, neon, preview=False):
    process = subprocess.Popen([
        sys.executable, "-c", "from scripts.verify_workspace import serve; serve()", str(port), "off" if neon else "on",
        "app.preview:app" if preview else "app.main:app",
    ], cwd=BACKEND, env=environment, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 35
        with httpx.Client(trust_env=False, timeout=2) as probe:
            while process.poll() is None and time.monotonic() < deadline:
                try:
                    if probe.get(base_url + "/ready").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.2)
            else:
                raise VerificationError("The loopback API did not become ready.")
        yield
    finally:
        process.stdin.close()
        if process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def upload_fixture(client):
    contents = io.BytesIO()
    root = FIXTURE / "project"
    with ZipFile(contents, "w") as archive:
        for path in sorted(root.rglob("*.py")):
            archive.write(path, path.relative_to(root).as_posix())
    return request(client, "POST", "repositories/upload",
                   files={"file": ("phase8-synthetic.zip", contents.getvalue())}).json()


def github_fixture(client, args):
    project = github.slug(args.github_repo)
    token = github.credentials(config.GITHUB_TOKEN) if args.allow_private else None
    require(not args.allow_private or token, "GITHUB_TOKEN is required for the authorized private repository check.")
    details = github.metadata(project, token, allow_private=args.allow_private)
    branch = args.branch or details["default_branch"]
    revision = github.revision(project, args.revision or branch, token)["sha"]
    credentials = {"token": token} if details["private"] else {}
    repo = request(client, "POST", "repositories/github", json={
        "url": args.github_repo, "ref": args.revision or branch, **credentials,
    }).json()
    require(branch in repo["branches"], "The selected branch was absent from the returned branch list.")
    return repo, revision, credentials


def completed_snapshot(client, repo):
    for _ in range(60):
        job = request(client, "GET", f"jobs/{repo['job']['id']}").json()
        if job["status"] not in {"queued", "running"}:
            require(job["status"] == "complete" and job["snapshot_id"], "Static repository scanning did not complete.")
            return job["snapshot_id"]
        time.sleep(0.5)
    raise VerificationError("Static repository scanning did not complete within the polling window.")


def verify_analysis(client, snap, revision, *, linked_source):
    graph = request(client, "GET", f"architecture/{snap}").json()
    require(graph["snapshot"]["revision"] == revision and graph["nodes"] and graph["edges"],
            "Expected pinned supported source components and relationships in the architecture graph.")
    dependencies = request(client, "GET", f"dependencies/{snap}").json()
    require(dependencies["edges"] == graph["edges"], "Dependency Explorer did not return the snapshot relationships.")
    edge = graph["edges"][0]
    node = next(item for item in graph["nodes"] if item["id"] == edge["target"])
    source = request(client, "GET", f"sources/{snap}", params={"path": node["path"]}).json()
    if linked_source:
        require(f"/blob/{revision}/" in (source["url"] or ""), "Source navigation was not pinned to the commit.")
    impact = request(client, "POST", f"impacts/{snap}", json={"component": node["id"]}).json()
    sample = {
        "Python": "\n\ndef _impacttrace_probe():\n    return 1\n",
        "JavaScript": "\nfunction impacttraceProbe() { return 1; }\n",
        "TypeScript": "\nfunction impacttraceProbe() { return 1; }\n",
        "JSX": "\nfunction impacttraceProbe() { return 1; }\n",
        "TSX": "\nfunction impacttraceProbe() { return 1; }\n",
        "Java": "\nclass ImpactTraceProbe {}\n",
        "C": "\nint impacttrace_probe(void) { return 1; }\n",
        "C++": "\nint impacttrace_probe() { return 1; }\n",
        "C/C++ header": "\nint impacttrace_probe(void);\n",
    }
    simulation = request(client, "POST", f"simulations/{snap}", json={
        "path": node["path"], "proposed": source["source"] + sample[node.get("language", "Python")],
    }).json()
    require(impact["result"]["roots"] and simulation["result"]["diff"],
            "Impact did not identify a changed component or the simulation did not produce a diff.")
    require(request(client, "GET", f"sources/{snap}", params={"path": node["path"]}).json() == source,
            "The simulation modified the original snapshot.")
    answer = request(client, "POST", f"assistant/{snap}", json={"question": f"Explain {node['id']}"}).json()
    require(answer["engine"] == "Deterministic" and any(item["id"] == node["id"] for item in answer["evidence"]),
            "Local evidence did not cite the selected component.")
    print(f"Pinned AST architecture, dependencies, source navigation, impact, simulation and Local evidence passed "
          f"({len(graph['nodes'])} components, {len(graph['edges'])} edges).")
    return graph, impact["id"], simulation["id"]


def verify_gemini(client):
    session(client, "demo")
    repo = request(client, "GET", "repositories").json()[0]
    require(repo["origin"] == "demo" and not repo["private"], "Expected the built-in synthetic demo repository.")
    snap = repo["snapshots"][0]["id"]
    question = {"question": "Explain the dependency relationships for store.pricing."}
    history = request(client, "GET", f"history/{snap}").json()["impacts"]
    graph = request(client, "GET", f"architecture/{snap}").json()
    local = request(client, "POST", f"assistant/{snap}", json=question).json()
    require(local["engine"] == "Deterministic", "Assistant used an external provider without opt-in.")
    ranked = request(client, "POST", f"assistant/{snap}", json={**question, "external": True}).json()
    require(ranked["engine"] == "Gemini", ranked["notice"] or "Assistant did not return a Gemini evidence ranking.")
    require(ranked["model"] and gemini.MODEL_ID.fullmatch(ranked["model"]), "Provider did not report the serving model.")
    evidence = ranked["evidence"]
    require(0 < len(evidence) <= 4 and all(entry in local["evidence"] for entry in evidence),
            "Assistant did not return a subset of the selected repository's evidence.")
    require(ranked["answer"] == " ".join(entry["description"] for entry in evidence),
            "Assistant included text outside the recorded evidence.")
    require(request(client, "GET", f"architecture/{snap}").json() == graph
            and request(client, "GET", f"history/{snap}").json()["impacts"] == history,
            "Provider ranking changed the deterministic graph or impact history.")
    print(f"Gemini assistant passed via {ranked['model']}. Verified {len(evidence)} evidence references, explicit opt-in, "
          "and consistent architecture and risk results.")


def run(args, local_db):
    if args.neon:
        require(neon_check(require_head=True), "Neon preflight failed before any test records were created.")
        print("Using live Neon with two uniquely named test accounts. Test records are retained.")
    else:
        print("Using a disposable SQLite database.")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    db_url = config.DATABASE_URL if args.neon else "sqlite:///" + local_db.as_posix()
    environment = dict(os.environ, APP_ENV="development", EMAIL_VERIFICATION="local-off", DATABASE_URL=db_url, DIRECT_DATABASE_URL=db_url,
                       ENABLE_AI="false", ENABLE_DEMO_MODE="false", ALLOWED_ORIGINS=url,
                       JWT_SECRET_KEY=secrets.token_urlsafe(48))
    settings = {"base_url": url, "headers": {"Origin": url}, "trust_env": False, "timeout": 45}
    if args.gemini:
        require(config.GEMINI_API_KEY, "The configured Gemini key is required.")
        environment.update(ENABLE_AI="true", ENABLE_DEMO_MODE="true", GEMINI_FALLBACK_MODEL="")
        with api_server(url, port, environment, neon=False), httpx.Client(**settings) as client:
            verify_gemini(client)
        return
    run_id = secrets.token_hex(8)
    owner = {"name": "Phase 8 owner", "email": f"phase8-{run_id}@example.test", "password": secrets.token_urlsafe(24)}
    other = {"name": "Phase 8 second account", "email": f"phase8-other-{run_id}@example.test",
             "password": secrets.token_urlsafe(24)}
    with httpx.Client(**settings) as client, httpx.Client(**settings) as stranger:
        with api_server(url, port, environment, neon=args.neon):
            user_id = session(client, "register", owner)
            require(session(client, "login", owner) == user_id, "Login changed the verified account.")
            session(stranger, "register", other)
            request(client, "PATCH", "settings", json={"theme": "light"})
            if args.github_repo:
                repo, revision, credentials = github_fixture(client, args)
            else:
                repo, revision = upload_fixture(client), None
            snap = completed_snapshot(client, repo)
            if revision is None:
                revision = request(client, "GET", f"architecture/{snap}").json()["snapshot"]["revision"]
            graph, impact, simulation = verify_analysis(client, snap, revision, linked_source=bool(args.github_repo))
            if args.github_repo:
                fresh = request(client, "POST", f"repository-health/{snap}", json={
                    "stage": "github", "external": True, **credentials,
                }).json()
                require(fresh["analyzed_revision"] == revision and fresh["verified_at"], "GitHub freshness lost snapshot scope.")
                print(f"GitHub freshness verified at {fresh['verified_at']}: {fresh['relation']} with {fresh['remote_revision']}.")
                require(request(client, "GET", f"architecture/{snap}").json() == graph,
                        "GitHub freshness modified the analyzed snapshot.")
            if args.pr:
                result = request(client, "POST", f"pull-requests/{snap}", json={"number": args.pr, **credentials}).json()["result"]
                require(result["git"]["base"] and result["git"]["head"] and result["git"]["files"] and result["diff"],
                        "Select an authorized pull request with a supported source diff in the analyzed scope.")
                print(f"GitHub PR comparison passed ({len(result['git']['files'])} changed files, "
                      f"{len(result['affected'])} affected components).")
            elif args.github_repo:
                print("GitHub PR analysis skipped. Use --pr with an authorized source pull request if available.")
            incident = None
            if not args.github_repo:
                logs = request(client, "POST", f"logs/{snap}/upload",
                               files={"file": ("phase8-synthetic.log", (FIXTURE / "checkout.log").read_bytes())}).json()
                require(logs["incidents"], "Synthetic log upload produced no incident.")
                incident = logs["incidents"][0]["id"]
                request(client, "PATCH", f"incident/{incident}", json={"status": "investigating"})
                request(stranger, "GET", f"incident/{incident}", status=404)
            report = request(client, "POST", f"reports/{snap}", json={"kind": "combined"}).json()["id"]
            require(request(client, "GET", f"report/{report}").content.startswith(b"%PDF-"), "Expected a generated PDF.")
            require(request(stranger, "GET", "repositories").json() == [], "The second account could list the first account's repository.")
            for route in (f"architecture/{snap}", f"sources/{snap}", f"jobs/{repo['job']['id']}", f"report/{report}"):
                request(stranger, "GET", route, status=404)
        with api_server(url, port, environment, neon=args.neon):
            require(session(client, "refresh") == user_id, "The session failed to refresh after restarting the API.")
            owned = request(client, "GET", "repositories").json()
            require(any(item["id"] == repo["id"] and any(row["id"] == snap for row in item["snapshots"]) for item in owned),
                    "Repository or snapshot did not survive the restart.")
            history = request(client, "GET", f"history/{snap}").json()["impacts"]
            require({impact, simulation} <= {item["id"] for item in history}, "Analysis history was missing after restart.")
            require(request(client, "GET", f"architecture/{snap}").json() == graph, "Architecture changed after restart.")
            require(request(client, "GET", "users/me").json()["preferences"]["theme"] == "light", "Settings were missing after restart.")
            require(request(client, "GET", f"report/{report}", params={"format": "json"}).json()["id"] == report,
                    "Report metadata was missing after restart.")
            if incident:
                require(request(client, "GET", f"incident/{incident}").json()["status"] == "investigating"
                        and request(client, "GET", f"logs/{snap}").json()["records"], "Logs or incident state were missing after restart.")
            request(client, "POST", "auth/logout")
            request(client, "GET", "users/me", status=401)
    print("Registration, login, ownership isolation, PDF, persisted history, settings, refresh and logout passed.")
    if incident:
        print("Synthetic logs and incident status persisted across the API process restart.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--neon", action="store_true", help="Write isolated synthetic test records to the configured live Neon database.")
    group.add_argument("--github-repo", help="Read an explicitly authorized repository into disposable SQLite.")
    group.add_argument("--gemini", action="store_true", help="Use a confirmed free project for one synthetic assistant request.")
    parser.add_argument("--branch")
    parser.add_argument("--revision", help="Optional immutable commit SHA for the selected branch.")
    parser.add_argument("--pr", type=int, help="Optional authorized PR number with changes in a supported language.")
    parser.add_argument("--allow-private", action="store_true", help="Allow the configured repository-scoped token to read this private repository.")
    args = parser.parse_args()
    if (args.branch or args.revision or args.pr is not None or args.allow_private) and not args.github_repo:
        parser.error("Branch, revision, PR and private reads require --github-repo.")
    if args.revision and not github.SHA.fullmatch(args.revision):
        parser.error("--revision must be a 40-character lowercase commit SHA.")
    if args.pr is not None and not 1 <= args.pr <= 2147483647:
        parser.error("--pr must be a positive PR number.")
    try:
        with TemporaryDirectory(prefix="impacttrace-verification-") as folder:
            run(args, Path(folder) / "phase8.db")
    except VerificationError as error:
        print(f"Verification stopped: {error}")
        return 1
    except github.GitHubError as error:
        print(f"GitHub verification stopped: {error.kind or 'provider response error'} "
              f"(upstream HTTP {error.upstream_status or 'unavailable'}).")
        return 1
    except Exception as error:
        print(f"Verification stopped ({type(error).__name__}).")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
