from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import DATABASE_URL


def utcnow():
    return datetime.now(UTC)


def iso(value):
    return value.replace(tzinfo=value.tzinfo or UTC).isoformat() if value else None


def uid():
    return uuid4().hex


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="developer")
    demo: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    account_status: Mapped[str] = mapped_column(String(16), default="legacy", server_default="legacy")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GeminiConsent(Base):
    __tablename__ = "gemini_consents"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[str] = mapped_column(String(48))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GeminiQuota(Base):
    __tablename__ = "gemini_quota"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ledger: Mapped[dict] = mapped_column(JSON)


class PendingRegistration(Base):
    __tablename__ = "pending_registrations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    email: Mapped[str | None] = mapped_column(String(254))
    name: Mapped[str | None] = mapped_column(String(100))
    password_hash: Mapped[str | None] = mapped_column(String(300))
    otp_digest: Mapped[str | None] = mapped_column(String(64))
    code_expires: Mapped[int] = mapped_column(Integer, default=0)
    flow_expires: Mapped[int] = mapped_column(Integer, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    resends: Mapped[int] = mapped_column(Integer, default=0)
    last_delivery: Mapped[int] = mapped_column(Integer, default=0)
    generation: Mapped[str | None] = mapped_column(String(32))
    consumed: Mapped[int | None] = mapped_column(Integer)


class PasswordRecovery(Base):
    __tablename__ = "password_recoveries"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email_key: Mapped[str | None] = mapped_column(String(64))
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    credential_digest: Mapped[str | None] = mapped_column(String(64))
    otp_digest: Mapped[str | None] = mapped_column(String(64))
    code_expires: Mapped[int] = mapped_column(Integer)
    flow_expires: Mapped[int] = mapped_column(Integer, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    resends: Mapped[int] = mapped_column(Integer, default=0)
    last_delivery: Mapped[int] = mapped_column(Integer)
    grant_digest: Mapped[str | None] = mapped_column(String(64))
    grant_expires: Mapped[int | None] = mapped_column(Integer)
    consumed: Mapped[int | None] = mapped_column(Integer)


class OtpDelivery(Base):
    __tablename__ = "otp_deliveries"
    __table_args__ = (Index("ix_otp_deliveries_email_created", "email_key", "created"),
                      Index("ix_otp_deliveries_ip_created", "ip_key", "created"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    email_key: Mapped[str] = mapped_column(String(64))
    ip_key: Mapped[str] = mapped_column(String(64))
    created: Mapped[int] = mapped_column(Integer, index=True)


class OtpLock(Base):
    __tablename__ = "otp_lock"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    held: Mapped[int] = mapped_column(Integer, default=0)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Repository(Base):
    __tablename__ = "repositories"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    origin: Mapped[str] = mapped_column(String(24))
    url: Mapped[str | None] = mapped_column(String(400))
    private: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Snapshot(Base):
    __tablename__ = "repository_snapshots"
    __table_args__ = (UniqueConstraint("repo_id", "revision", "branch"),
                      Index("ix_snapshots_repo_created", "repo_id", "created", "id"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    repo_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    branch: Mapped[str] = mapped_column(String(250))
    revision: Mapped[str] = mapped_column(String(128))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    findings: Mapped[dict] = mapped_column(JSON)


class WorkflowInterpretation(Base):
    __tablename__ = "workflow_interpretations"
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), primary_key=True)
    configuration: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON)


class SourceFile(Base):
    __tablename__ = "source_files"
    __table_args__ = (UniqueConstraint("snapshot_id", "path"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(Text)


class Component(Base):
    __tablename__ = "software_components"
    __table_args__ = (UniqueConstraint("snapshot_id", "qualified_name"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    qualified_name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(32))
    evidence: Mapped[dict] = mapped_column(JSON)


class Dependency(Base):
    __tablename__ = "dependency_edges"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(Text)
    target: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSON)


class Commit(Base):
    __tablename__ = "commits"
    __table_args__ = (UniqueConstraint("repo_id", "sha"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    repo_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    sha: Mapped[str] = mapped_column(String(128))
    details: Mapped[dict] = mapped_column(JSON)


class Job(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (Index("ix_jobs_status_created", "status", "created"),
                      Index("ix_jobs_repo_created", "repo_id", "created", "id"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    repo_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(150), default="Queued")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    payload: Mapped[dict | None] = mapped_column(JSON)
    snapshot_id: Mapped[str | None] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="SET NULL"))


class Impact(Base):
    __tablename__ = "impact_analyses"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(220))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    result: Mapped[dict] = mapped_column(JSON)


class LogUpload(Base):
    __tablename__ = "log_metadata"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(240))
    record_count: Mapped[int] = mapped_column(Integer)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LogRecord(Base):
    __tablename__ = "incident_events"
    __table_args__ = (Index("ix_events_snapshot_time", "snapshot_id", "timestamp"),
                      Index("ix_events_snapshot_fingerprint_time", "snapshot_id", "fingerprint", "timestamp", "id"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"))
    upload_id: Mapped[str] = mapped_column(ForeignKey("log_metadata.id", ondelete="CASCADE"), index=True)
    timestamp: Mapped[str | None] = mapped_column(String(45))
    severity: Mapped[str] = mapped_column(String(16))
    fingerprint: Mapped[str | None] = mapped_column(String(24), index=True)
    evidence: Mapped[dict] = mapped_column(JSON)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (UniqueConstraint("snapshot_id", "fingerprint"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    fingerprint: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(20), default="open")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    details: Mapped[dict] = mapped_column(JSON)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(220))
    kind: Mapped[str] = mapped_column(String(35))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sections: Mapped[list] = mapped_column(JSON)


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(40))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def create_database(url, *, runtime=False):
    if url.startswith("sqlite"):
        options = {"connect_args": {"check_same_thread": False}}
        if url.endswith(":memory:"):
            options["poolclass"] = StaticPool
        engine = create_engine(url, hide_parameters=True, **options)

        @event.listens_for(engine, "connect")
        def sqlite_settings(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=6000")
            connection.execute("PRAGMA journal_mode=WAL")
    else:
        connect_args = {"connect_timeout": 4 if runtime else 8}
        if runtime:
            connect_args["prepare_threshold"] = None
        engine = create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2, pool_timeout=10, hide_parameters=True,
                               connect_args=connect_args)
        if runtime:
            @event.listens_for(engine, "begin")
            def runtime_timeouts(connection):
                connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
                connection.exec_driver_sql("SET LOCAL lock_timeout = '3s'")
    return engine


engine = create_database(DATABASE_URL, runtime=True)
DB = sessionmaker(engine, expire_on_commit=False)
