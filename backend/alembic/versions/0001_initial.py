"""Create the initial ImpactTrace schema."""

from alembic import op
import sqlalchemy as sa

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('users',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('email', sa.String(length=254), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('password', sa.String(length=300), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('demo', sa.Integer(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('preferences', sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )
    op.create_table('audit_logs',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.String(length=32), nullable=False),
        sa.Column('action', sa.String(length=40), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_audit_logs_user_id', 'audit_logs', ['user_id'], unique=False)
    op.create_table('repositories',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('origin', sa.String(length=24), nullable=False),
        sa.Column('url', sa.String(length=400), nullable=True),
        sa.Column('private', sa.Integer(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_repositories_user_id', 'repositories', ['user_id'], unique=False)
    op.create_table('sessions',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.String(length=32), nullable=False),
        sa.Column('refresh_hash', sa.String(length=64), nullable=False),
        sa.Column('expires', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('refresh_hash'),
    )
    op.create_index('ix_sessions_expires', 'sessions', ['expires'], unique=False)
    op.create_index('ix_sessions_user_id', 'sessions', ['user_id'], unique=False)
    op.create_table('commits',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('repo_id', sa.String(length=32), nullable=False),
        sa.Column('sha', sa.String(length=128), nullable=False),
        sa.Column('details', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['repo_id'], ['repositories.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('repo_id', 'sha'),
    )
    op.create_index('ix_commits_repo_id', 'commits', ['repo_id'], unique=False)
    op.create_table('repository_snapshots',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('repo_id', sa.String(length=32), nullable=False),
        sa.Column('branch', sa.String(length=250), nullable=False),
        sa.Column('revision', sa.String(length=128), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('findings', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['repo_id'], ['repositories.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('repo_id', 'revision', 'branch'),
    )
    op.create_index('ix_repository_snapshots_repo_id', 'repository_snapshots', ['repo_id'], unique=False)
    op.create_table('analysis_jobs',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('repo_id', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False),
        sa.Column('progress', sa.Integer(), nullable=False),
        sa.Column('stage', sa.String(length=150), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=True),
        sa.Column('snapshot_id', sa.String(length=32), nullable=True),
        sa.ForeignKeyConstraint(['repo_id'], ['repositories.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_analysis_jobs_repo_id', 'analysis_jobs', ['repo_id'], unique=False)
    op.create_index('ix_jobs_status_created', 'analysis_jobs', ['status', 'created'], unique=False)
    op.create_table('dependency_edges',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('source', sa.Text(), nullable=False),
        sa.Column('target', sa.Text(), nullable=False),
        sa.Column('evidence', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_dependency_edges_snapshot_id', 'dependency_edges', ['snapshot_id'], unique=False)
    op.create_table('impact_analyses',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('kind', sa.String(length=30), nullable=False),
        sa.Column('title', sa.String(length=220), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('result', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_impact_analyses_snapshot_id', 'impact_analyses', ['snapshot_id'], unique=False)
    op.create_table('incidents',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('fingerprint', sa.String(length=24), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('details', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('snapshot_id', 'fingerprint'),
    )
    op.create_index('ix_incidents_snapshot_id', 'incidents', ['snapshot_id'], unique=False)
    op.create_table('log_metadata',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('filename', sa.String(length=240), nullable=False),
        sa.Column('record_count', sa.Integer(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_log_metadata_snapshot_id', 'log_metadata', ['snapshot_id'], unique=False)
    op.create_table('reports',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=220), nullable=False),
        sa.Column('kind', sa.String(length=35), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sections', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_reports_snapshot_id', 'reports', ['snapshot_id'], unique=False)
    op.create_table('software_components',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('qualified_name', sa.Text(), nullable=False),
        sa.Column('kind', sa.String(length=32), nullable=False),
        sa.Column('evidence', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('snapshot_id', 'qualified_name'),
    )
    op.create_index('ix_software_components_snapshot_id', 'software_components', ['snapshot_id'], unique=False)
    op.create_table('source_files',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('path', sa.String(length=500), nullable=False),
        sa.Column('source', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('snapshot_id', 'path'),
    )
    op.create_index('ix_source_files_snapshot_id', 'source_files', ['snapshot_id'], unique=False)
    op.create_table('incident_events',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('snapshot_id', sa.String(length=32), nullable=False),
        sa.Column('upload_id', sa.String(length=32), nullable=False),
        sa.Column('timestamp', sa.String(length=45), nullable=True),
        sa.Column('severity', sa.String(length=16), nullable=False),
        sa.Column('fingerprint', sa.String(length=24), nullable=True),
        sa.Column('evidence', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['repository_snapshots.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['upload_id'], ['log_metadata.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_events_snapshot_time', 'incident_events', ['snapshot_id', 'timestamp'], unique=False)
    op.create_index('ix_incident_events_fingerprint', 'incident_events', ['fingerprint'], unique=False)
    op.create_index('ix_incident_events_upload_id', 'incident_events', ['upload_id'], unique=False)


def downgrade():
    op.drop_table('incident_events')
    op.drop_table('source_files')
    op.drop_table('software_components')
    op.drop_table('reports')
    op.drop_table('log_metadata')
    op.drop_table('incidents')
    op.drop_table('impact_analyses')
    op.drop_table('dependency_edges')
    op.drop_table('analysis_jobs')
    op.drop_table('repository_snapshots')
    op.drop_table('commits')
    op.drop_table('sessions')
    op.drop_table('repositories')
    op.drop_table('audit_logs')
    op.drop_table('users')
