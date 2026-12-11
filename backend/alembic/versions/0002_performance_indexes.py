"""Index snapshot-scoped incident sampling and recent repository activity."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_snapshots_repo_created", "repository_snapshots", ["repo_id", "created", "id"]),
    ("ix_jobs_repo_created", "analysis_jobs", ["repo_id", "created", "id"]),
    ("ix_events_snapshot_fingerprint_time", "incident_events", ["snapshot_id", "fingerprint", "timestamp", "id"]),
)


def upgrade():
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)


def downgrade():
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
