"""Live job sources: jobs.meta for source facts (FreeHire slug, seniority, employment type, work mode, freshness).

Revision ID: 0005_job_meta
Revises: 0004_resume_library
"""
from alembic import op

revision = "0005_job_meta"
down_revision = "0004_resume_library"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE jobs ADD COLUMN meta jsonb NOT NULL DEFAULT '{}'::jsonb")
    op.execute("CREATE INDEX IF NOT EXISTS jobs_source_idx ON jobs (source_id, is_live)")
    op.execute("CREATE INDEX IF NOT EXISTS jobs_employment_type_idx ON jobs ((meta->>'employment_type'))")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS jobs_employment_type_idx")
    op.execute("DROP INDEX IF EXISTS jobs_source_idx")
    op.execute("ALTER TABLE jobs DROP COLUMN IF EXISTS meta")
