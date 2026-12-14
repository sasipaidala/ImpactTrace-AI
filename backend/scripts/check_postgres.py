"""Read-only Neon connectivity, schema and query-plan probes."""

from contextlib import contextmanager
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from app import config
from app.database import Base, create_database
from app.integrations.transport import failure_kind

INDEXES = {
    "ix_snapshots_repo_created": ("repository_snapshots", ["repo_id", "created", "id"]),
    "ix_jobs_repo_created": ("analysis_jobs", ["repo_id", "created", "id"]),
    "ix_events_snapshot_fingerprint_time": ("incident_events", ["snapshot_id", "fingerprint", "timestamp", "id"]),
}


def neon_urls(runtime, migration):
    if not runtime or not migration:
        raise ValueError("Expected matching pooled and direct Neon URLs with a required TLS mode.")
    pooled, direct = urls = tuple(map(make_url, (runtime, migration)))
    if not (
        all(url.drivername == "postgresql+psycopg" and url.host and url.host.endswith(".neon.tech")
            and url.query.get("sslmode") in {"require", "verify-ca", "verify-full"}
            and not {"service", "host", "hostaddr", "dbname", "port", "user", "password"}.intersection(url.query)
            for url in urls)
        and "-pooler." in pooled.host and pooled.host.replace("-pooler.", ".", 1) == direct.host
        and (pooled.port or 5432) == (direct.port or 5432)
        and pooled.database == direct.database
    ):
        raise ValueError("Expected matching pooled and direct Neon URLs with a required TLS mode.")
    return urls


@contextmanager
def readonly(connection):
    with connection.begin():
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        connection.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
        connection.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
        yield connection


def schema_status(connection, *, require_head=False):
    latest = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "alembic")).get_heads()
    migration = MigrationContext.configure(connection, opts={
        "compare_type": True,
        "include_name": lambda name, kind, _: kind != "table" or name in Base.metadata.tables,
    })
    installed = migration.get_current_heads()
    print(f"Neon Alembic: local head {', '.join(latest)}; live revision "
          f"{', '.join(installed) if installed in [('0001',), tuple(latest)] else 'unknown or absent'}.")
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    missing_tables = set(Base.metadata.tables) - tables
    print(f"Neon application tables: {len(Base.metadata.tables) - len(missing_tables)}/{len(Base.metadata.tables)} present.")
    if missing_tables:
        print(f"  Missing: {', '.join(sorted(missing_tables))}.")
    pending = set()
    unexpected_indexes = False
    for name, (table, columns) in INDEXES.items():
        match = next((index for index in inspector.get_indexes(table) if index["name"] == name), None) if table in tables else None
        valid = bool(match and match["column_names"] == columns and not match["unique"] and connection.execute(text("""
            SELECT i.indisvalid AND i.indisready AND i.indpred IS NULL AND am.amname = 'btree'
            FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am am ON am.oid = c.relam
            WHERE c.relname = :name AND i.indrelid = to_regclass(:table)
        """), {"name": name, "table": table}).scalar())
        print(f"  {name}: {'present and valid' if valid else 'invalid or unexpected definition' if match else 'absent'}.")
        if not match and installed == ("0001",):
            pending.add(name)
        elif not valid:
            unexpected_indexes = True
    differences = compare_metadata(migration, Base.metadata)
    missing_indexes = {value.name for action, *items in differences if action == "add_index" for value in items}
    compatible = (not missing_tables and not unexpected_indexes and missing_indexes == pending and len(differences) == len(pending)
                  and (installed == tuple(latest) or installed == ("0001",) and pending == set(INDEXES)))
    print(f"Neon ORM comparison: {'compatible at head' if compatible and not pending else 'compatible with migration work pending' if compatible else 'unexpected schema or migration differences'}.")
    if require_head and installed != tuple(latest):
        print("Neon persistence verification requires the current application migration head.")
        return False
    return compatible


def plans(connection):
    repo = connection.exec_driver_sql("SELECT id FROM repositories LIMIT 1").scalar()
    event = connection.exec_driver_sql("SELECT snapshot_id, fingerprint FROM incident_events WHERE fingerprint IS NOT NULL LIMIT 1").first()
    queries = (
        ("snapshot history", "SELECT id FROM repository_snapshots WHERE repo_id = :repo ORDER BY created DESC, id DESC LIMIT 12",
         {"repo": repo or "0" * 32}),
        ("latest job", "SELECT id FROM analysis_jobs WHERE repo_id = :repo ORDER BY created DESC, id DESC LIMIT 1",
         {"repo": repo or "0" * 32}),
        ("incident fingerprint sample", "SELECT evidence FROM incident_events WHERE snapshot_id = :snap AND fingerprint = :fingerprint ORDER BY timestamp DESC, id DESC LIMIT 400",
         dict(zip(("snap", "fingerprint"), event or ("0" * 32, "0" * 24)))),
    )
    for label, query, params in queries:
        plan = connection.execute(text("EXPLAIN (FORMAT JSON) " + query), params).scalar_one()[0]["Plan"]
        nodes, display = [plan], []
        while nodes:
            node = nodes.pop()
            display.append(node["Node Type"] + (" (" + node["Index Name"] + ")" if "Index Name" in node else ""))
            nodes.extend(node.get("Plans", []))
        print(f"Neon {label} plan: {', '.join(display)}.")
    if not repo or not event:
        print("Neon plans: empty tables used placeholder predicates where samples were unavailable.")


def neon_check(*, require_head=False):
    try:
        urls = neon_urls(config.DATABASE_URL, config.DIRECT_DATABASE_URL)
    except (TypeError, ValueError):
        print("Neon configuration: expected matching pooled and direct Neon PostgreSQL URLs with required TLS.")
        return False
    print("Neon configuration: matching pooled/direct targets and required TLS.")
    print("Neon database roles: distinct." if urls[0].username != urls[1].username else "Neon database roles: shared.")
    passed = True
    for label, url in zip(("pooled runtime", "direct migration"), urls):
        engine = create_database(url.render_as_string(hide_password=False), runtime="runtime" in label)
        try:
            with engine.connect() as connection, readonly(connection):
                if connection.exec_driver_sql("SELECT 1").scalar_one() != 1:
                    raise RuntimeError("Unexpected SELECT 1 response.")
                tls = bool(connection.connection.driver_connection.pgconn.ssl_in_use)
                print(f"Neon {label}: SELECT 1 passed; client TLS {'negotiated' if tls else 'absent'} (sslmode={url.query['sslmode']}).")
                if not tls:
                    passed = False
                elif label == "direct migration":
                    passed = schema_status(connection, require_head=require_head) and passed
                else:
                    plans(connection)
        except DBAPIError as error:
            kind = failure_kind(error)
            if kind == "connection" and getattr(error.orig, "sqlstate", "") not in (None, ""):
                kind = "database query"
            print(f"Neon {label}: {kind} failure.")
            passed = False
        except Exception as error:
            print(f"Neon {label}: schema or diagnostic failure ({type(error).__name__}).")
            passed = False
        finally:
            engine.dispose()
    return passed


if __name__ == "__main__":
    raise SystemExit(0 if neon_check() else 1)
