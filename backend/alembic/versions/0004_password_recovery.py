"""Add password recovery challenges and single-use reset grants."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "password_recoveries", sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("email_key", sa.String(64)),
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("credential_digest", sa.String(64)), sa.Column("otp_digest", sa.String(64)),
        sa.Column("code_expires", sa.Integer(), nullable=False), sa.Column("flow_expires", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False), sa.Column("resends", sa.Integer(), nullable=False),
        sa.Column("last_delivery", sa.Integer(), nullable=False), sa.Column("grant_digest", sa.String(64)),
        sa.Column("grant_expires", sa.Integer()), sa.Column("consumed", sa.Integer()),
    )
    op.create_index("ix_password_recoveries_flow_expires", "password_recoveries", ["flow_expires"])
    op.create_index("ix_password_recoveries_user_id", "password_recoveries", ["user_id"])


def downgrade():
    op.drop_table("password_recoveries")
