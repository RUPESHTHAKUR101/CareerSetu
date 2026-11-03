"""Assessment history (progress over time) and market refresh runs.

* assessment_snapshots: one row per score (auto-saved), with the readiness at that moment, so /progress can show a
  trend and "+N since last time". Demo rows seeded by scripts/reset_demo carry is_demo = true.
* market_runs: each market-data refresh started from the placement-cell dashboard (status, source, counts, errors).

Revision ID: 0003_progress_market_runs
Revises: 0002_readiness_market
"""
from alembic import op

revision = "0003_progress_market_runs"
down_revision = "0002_readiness_market"
branch_labels = None
depends_on = None

UPGRADE = r"""
CREATE TABLE assessment_snapshots (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role_id uuid NOT NULL REFERENCES roles(id),
  score_id uuid REFERENCES resume_scores(id) ON DELETE SET NULL,
  total numeric(5,2) NOT NULL CHECK (total BETWEEN 0 AND 100),
  readiness numeric(5,2) CHECK (readiness BETWEEN 0 AND 100),
  components jsonb NOT NULL DEFAULT '{}'::jsonb,
  market_snapshot_id uuid REFERENCES role_market_snapshots(id),
  is_demo boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX assessment_snapshots_user_idx ON assessment_snapshots (user_id, role_id, created_at);

CREATE TABLE market_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  started_by uuid REFERENCES users(id) ON DELETE SET NULL,
  source text NOT NULL,
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
  is_sample boolean NOT NULL DEFAULT false,
  postings int NOT NULL DEFAULT 0,
  snapshots int NOT NULL DEFAULT 0,
  changed jsonb NOT NULL DEFAULT '[]'::jsonb,
  errors jsonb NOT NULL DEFAULT '[]'::jsonb,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz
);
CREATE INDEX market_runs_started_idx ON market_runs (started_at DESC);
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS market_runs")
    op.execute("DROP TABLE IF EXISTS assessment_snapshots")
