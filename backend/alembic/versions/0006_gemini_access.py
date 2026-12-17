"""Store versioned Gemini consent and an atomic bounded generation ledger."""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gemini_consents",
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.String(48), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "gemini_quota",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ledger", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("gemini_quota")
    op.drop_table("gemini_consents")
