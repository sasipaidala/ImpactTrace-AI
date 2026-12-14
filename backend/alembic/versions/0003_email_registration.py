"""Add email verification status, pending registration and persistent delivery limits."""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("account_status", sa.String(16), nullable=False, server_default="legacy"))
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True)))
    op.create_table("pending_registrations",
                    sa.Column("id", sa.String(32), primary_key=True),
                    sa.Column("email", sa.String(254)), sa.Column("name", sa.String(100)),
                    sa.Column("password_hash", sa.String(300)), sa.Column("otp_digest", sa.String(64)),
                    sa.Column("code_expires", sa.Integer(), nullable=False),
                    sa.Column("flow_expires", sa.Integer(), nullable=False),
                    sa.Column("attempts", sa.Integer(), nullable=False), sa.Column("resends", sa.Integer(), nullable=False),
                    sa.Column("last_delivery", sa.Integer(), nullable=False), sa.Column("generation", sa.String(32)),
                    sa.Column("consumed", sa.Integer()))
    op.create_index("ix_pending_registrations_flow_expires", "pending_registrations", ["flow_expires"])
    op.create_table("otp_deliveries", sa.Column("id", sa.String(32), primary_key=True),
                    sa.Column("email_key", sa.String(64), nullable=False), sa.Column("ip_key", sa.String(64), nullable=False),
                    sa.Column("created", sa.Integer(), nullable=False))
    op.create_index("ix_otp_deliveries_created", "otp_deliveries", ["created"])
    op.create_index("ix_otp_deliveries_email_created", "otp_deliveries", ["email_key", "created"])
    op.create_index("ix_otp_deliveries_ip_created", "otp_deliveries", ["ip_key", "created"])
    op.create_table("otp_lock", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("held", sa.Integer(), nullable=False))


def downgrade():
    op.drop_table("otp_lock")
    op.drop_table("otp_deliveries")
    op.drop_table("pending_registrations")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "account_status")
