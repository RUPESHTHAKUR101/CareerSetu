"""Readiness dashboard, roadmap progress, market-adaptive scoring, outreach writer and tracker additions.

* roadmap_progress: one row per ticked roadmap goal (student dashboard, weekly streak).
* readiness_configs: versioned weights for the readiness score (computed in code, same in both languages).
* role_market_snapshots: extends the existing table (0001) with source, notes, sample flag and the calibrated
  per-skill weights' scoring-config version, instead of adding a duplicate market table.
* outreach_drafts.meta: subject line, tone, target and options for the new draft types.
* app_stage gains 'drafted' (Saved -> Drafted -> Applied -> Interview -> Offer / Rejected).

Revision ID: 0002_readiness_market
Revises: 0001_initial
"""
from alembic import op

revision = "0002_readiness_market"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

UPGRADE = r"""
CREATE TABLE roadmap_progress (
  id bigserial PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  roadmap_id uuid NOT NULL REFERENCES roadmaps(id) ON DELETE CASCADE,
  week smallint NOT NULL CHECK (week BETWEEN 1 AND 52),
  goal_index smallint NOT NULL CHECK (goal_index BETWEEN 0 AND 50),
  done_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (roadmap_id, week, goal_index)
);
CREATE INDEX roadmap_progress_user_idx ON roadmap_progress (user_id, done_at DESC);

CREATE TABLE readiness_configs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  version int NOT NULL UNIQUE,
  weights jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO readiness_configs (version, weights) VALUES
  (1, '{"role_score": 0.50, "roadmap_progress": 0.25, "profile_completeness": 0.15, "application_activity": 0.10}');

ALTER TABLE role_market_snapshots
  ADD COLUMN source text NOT NULL DEFAULT 'curated',
  ADD COLUMN notes text,
  ADD COLUMN is_sample boolean NOT NULL DEFAULT false,
  ADD COLUMN config_version int;
CREATE INDEX role_market_snapshots_role_idx ON role_market_snapshots (role_id, created_at DESC);

ALTER TABLE outreach_drafts ADD COLUMN meta jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TYPE app_stage ADD VALUE IF NOT EXISTS 'drafted' AFTER 'saved';
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    # Postgres cannot drop an enum value; 'drafted' rows are moved back to 'saved' and the value stays unused.
    op.execute("UPDATE applications SET stage = 'saved' WHERE stage = 'drafted'")
    op.execute("ALTER TABLE outreach_drafts DROP COLUMN IF EXISTS meta")
    op.execute("DROP INDEX IF EXISTS role_market_snapshots_role_idx")
    op.execute("ALTER TABLE role_market_snapshots DROP COLUMN IF EXISTS source, DROP COLUMN IF EXISTS notes, "
               "DROP COLUMN IF EXISTS is_sample, DROP COLUMN IF EXISTS config_version")
    op.execute("DROP TABLE IF EXISTS readiness_configs")
    op.execute("DROP TABLE IF EXISTS roadmap_progress")
