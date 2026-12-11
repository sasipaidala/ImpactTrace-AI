"""Profile synthetic Phase 7 workloads against a disposable SQLite database."""

import cProfile
import json
import os
import pstats
import statistics
import tempfile
from collections import defaultdict
from pathlib import Path
from time import perf_counter


def source_fixture(count):
    return {
        f"service_{index:03}.py": (
            (f"from service_{index - 1:03} import compute as previous\n" if index else "")
            + "def compute(value):\n    return " + ("previous(value) + 1" if index else "value") + "\n"
            + "\nclass Service:\n    def execute(self, value):\n        return compute(value)\n"
        )
        for index in range(count)
    }


def log_fixture():
    # Forty groups, each with ten records. Logs contain no real identifiers.
    return "\n".join(json.dumps({
        "timestamp": f"2026-12-10T08:{index // 60:02}:{index % 60:02}Z",
        "level": "ERROR",
        "exception": f"Service{chr(65 + index % 40 % 26)}{chr(65 + index % 40 // 26)}Error",
        "message": f"Fixture failure for group {index % 40}",
        "traceback": 'File "service_000.py", line 2, in compute',
    }) for index in range(400))


def measure(operation, count=20, profile=False):
    operation()
    samples = []
    for _ in range(count):
        start = perf_counter()
        operation()
        samples.append((perf_counter() - start) * 1000)
    result = {"median_ms": round(statistics.median(samples), 3), "p95_ms": round(sorted(samples)[(95 * count + 99) // 100 - 1], 3)}
    if profile:
        profiler = cProfile.Profile()
        profiler.runcall(operation)
        stats = pstats.Stats(profiler)
        entries = sorted(stats.stats.items(), key=lambda entry: entry[1][2], reverse=True)[:5]
        result["profile_self_ms"] = [
            [f"{Path(key[0]).name}:{key[2]}", round(value[2] * 1000, 3)] for key, value in entries
        ]
    return result


def benchmark():
    import httpx
    from sqlalchemy import event
    from starlette.testclient import TestClient

    from app import config, services
    from app.database import DB, Job, Repository, User, engine
    from app.engines import impacttrace, incidentbrain, repomind
    from app.main import app
    from app.security.auth import access_token, make_session

    assert not config.AI and engine.dialect.name == "sqlite"
    files = source_fixture(160)
    small = source_fixture(1)
    scanned = repomind.analyze(files)
    scanned["metrics"] = repomind.graph_metrics(scanned)
    tiny = repomind.analyze(small)
    text = log_fixture()
    records = incidentbrain.parse_logs(text, "fixture.jsonl")
    queries = []
    sql_ms = []

    def before_sql(_conn, _cursor, statement, _params, context, _many):
        queries.append(statement.split()[0].upper())
        context.benchmark_start = perf_counter()

    def after_sql(_conn, _cursor, _statement, _params, context, _many):
        sql_ms.append((perf_counter() - context.benchmark_start) * 1000)

    def sample(operation, count=20):
        counts, durations = [], []

        def run():
            queries.clear()
            sql_ms.clear()
            operation()
            counts.append(len(queries))
            durations.append(sum(sql_ms))

        result = measure(run, count)
        return {**result, "sql_statements": statistics.median(counts), "sql_cursor_median_ms": round(statistics.median(durations), 3)}

    with TestClient(app) as client:
        with DB.begin() as db:
            user = User(email="fixture@example.test", name="Fixture", password="unused")
            db.add(user)
            db.flush()
            repos = [Repository(user_id=user.id, name=f"Fixture {i}", origin="upload") for i in range(12)]
            db.add_all(repos)
            db.flush()
            repo = repos[0]
            snap = services.store_snapshot(db, repo.id, files, "main", "fixture", scanned)
            for item in repos:
                for i in range(3):
                    services.store_snapshot(db, item.id, small, "main", f"tiny-{i}", tiny)
                db.add(Job(repo_id=item.id, status="complete", progress=100, stage="Snapshot ready"))
            session, _ = make_session(db, user)
            token = access_token(user, session)
            snapshot_id = snap.id

        headers = {"Authorization": f"Bearer {token}"}

        def request(method, path, **kwargs):
            response = client.request(method, "/api/v1" + path, headers=headers, **kwargs)
            response.raise_for_status()
            return response.json()

        def ingest():
            with DB() as db:
                result = services.ingest_logs(db, snap, repo, "fixture.jsonl", text, [])
                assert result["records"] == 400
                db.rollback()
                return len(result["incidents"])

        def scan_job():
            with DB.begin() as db:
                job, _ = services.enqueue(db, repo, files, "benchmark", f"job-{next(revisions)}")
            services.run_job(job.id)
            with DB.begin() as db:
                from app.database import Snapshot
                finished = db.get(Job, job.id)
                assert finished.status == "complete"
                db.delete(db.get(Snapshot, finished.snapshot_id))
                db.delete(finished)

        revisions = iter(range(100))
        event.listen(engine, "before_cursor_execute", before_sql)
        event.listen(engine, "after_cursor_execute", after_sql)
        request("POST", f"/logs/{snapshot_id}/upload", files={"file": ("fixture.jsonl", text)})
        groups = ingest()
        endpoints = {
            "repositories": lambda: request("GET", "/repositories"),
            "overview": lambda: request("GET", f"/overview?snapshot={snapshot_id}"),
            "architecture": lambda: request("GET", f"/architecture/{snapshot_id}"),
            "source": lambda: request("GET", f"/sources/{snapshot_id}?path=service_000.py"),
            "logs": lambda: request("GET", f"/logs/{snapshot_id}?severity=ERROR"),
            "incidents": lambda: request("GET", f"/incidents/{snapshot_id}"),
            "history": lambda: request("GET", f"/history/{snapshot_id}"),
            "simulation": lambda: request("POST", f"/simulations/{snapshot_id}", json={
                "path": "service_000.py", "proposed": files["service_000.py"].replace("return value", "return value + 1"),
            }),
        }
        results = {key: sample(call) for key, call in endpoints.items()}
        results["persist_scan"] = sample(scan_job, 8)
        results["ingest_400_existing_groups"] = sample(ingest)
        query_plans = {}
        with engine.connect() as connection:
            for name, sql in {
                "incident_group_sample": "SELECT evidence FROM incident_events WHERE snapshot_id=? AND fingerprint=? ORDER BY timestamp LIMIT 400",
                "latest_repo_job": "SELECT id FROM analysis_jobs WHERE repo_id=? ORDER BY created DESC LIMIT 1",
            }.items():
                query_plans[name] = [row[3] for row in connection.exec_driver_sql("EXPLAIN QUERY PLAN " + sql, (snapshot_id, "fixture") if name == "incident_group_sample" else (repo.id,))]
        event.remove(engine, "before_cursor_execute", before_sql)
        event.remove(engine, "after_cursor_execute", after_sql)

    by_group = defaultdict(list)
    for index, record in enumerate(records):
        by_group[incidentbrain.fingerprint(record)].append({"id": str(index), **record})
    engines = {
        "ast_scan": lambda: repomind.analyze(files),
        "graph_metrics": lambda: repomind.graph_metrics(scanned),
        "impact": lambda: impacttrace.compute(scanned, selection="service_000"),
        "simulation": lambda: impacttrace.simulate(files, scanned, "service_000.py", files["service_000.py"] + "\n"),
        "log_parse": lambda: incidentbrain.parse_logs(text, "fixture.jsonl"),
        "incident_correlation": lambda: [incidentbrain.correlate(rows, scanned, [], [], []) for rows in by_group.values()],
    }
    print(json.dumps({
        "fixture": {"files": len(files), "nodes": len(scanned["nodes"]), "edges": len(scanned["edges"]), "records": len(records), "groups": groups},
        "framework": type(app).__name__, "httpx": httpx.__version__, "endpoints_and_persistence": results, "query_plans": query_plans,
        "engines": {key: measure(call, profile=True) for key, call in engines.items()},
    }, indent=2))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="impacttrace-perf-") as path:
        url = "sqlite:///" + (Path(path) / "benchmark.db").as_posix()
        os.environ.update(APP_ENV="development", ENABLE_AI="false", ENABLE_DEMO_MODE="false", DATABASE_URL=url, DIRECT_DATABASE_URL=url)
        from app.database import engine

        try:
            benchmark()
        finally:
            engine.dispose()
