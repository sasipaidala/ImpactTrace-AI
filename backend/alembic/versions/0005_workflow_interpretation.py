"""Persist the current validated workflow interpretation per snapshot."""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workflow_interpretations",
                    sa.Column("snapshot_id", sa.String(32), sa.ForeignKey("repository_snapshots.id", ondelete="CASCADE"),
                              primary_key=True),
                    sa.Column("configuration", sa.String(64), nullable=False),
                    sa.Column("result", sa.JSON(), nullable=False))


def downgrade():
    op.drop_table("workflow_interpretations")
