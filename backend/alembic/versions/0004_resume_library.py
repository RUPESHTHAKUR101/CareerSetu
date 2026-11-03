"""Resume library: several resumes per student, one of them active.

* resumes.label: the name the student gives a version ("Data analyst CV", "Internship 2026"); file_name: the
  uploaded file's original name (for display only; the stored key is hashed).
* At most one active resume per student (partial unique index). Older rows that broke this are repaired first.
* roadmaps.score_id now nulls out when its score goes, so a resume (and its scores) can be deleted even after a
  roadmap was built from it. Before this, deleting such a resume failed on the foreign key.

Revision ID: 0004_resume_library
Revises: 0003_progress_market_runs
"""
from alembic import op

revision = "0004_resume_library"
down_revision = "0003_progress_market_runs"
branch_labels = None
depends_on = None

UPGRADE = r"""
ALTER TABLE resumes ADD COLUMN label text CHECK (char_length(label) <= 80);
ALTER TABLE resumes ADD COLUMN file_name text;
UPDATE resumes SET file_name = regexp_replace(file_key, '^.*/[0-9a-f]{16}-', '') WHERE file_key IS NOT NULL;

-- keep only the newest active resume per student
UPDATE resumes r SET is_current = false
 WHERE is_current AND EXISTS (SELECT 1 FROM resumes n WHERE n.user_id = r.user_id AND n.is_current
                               AND (n.created_at, n.id) > (r.created_at, r.id));
CREATE UNIQUE INDEX resumes_one_current ON resumes (user_id) WHERE is_current;

ALTER TABLE roadmaps DROP CONSTRAINT IF EXISTS roadmaps_score_id_fkey;
ALTER TABLE roadmaps ADD CONSTRAINT roadmaps_score_id_fkey
  FOREIGN KEY (score_id) REFERENCES resume_scores(id) ON DELETE SET NULL;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute("ALTER TABLE roadmaps DROP CONSTRAINT IF EXISTS roadmaps_score_id_fkey")
    op.execute("ALTER TABLE roadmaps ADD CONSTRAINT roadmaps_score_id_fkey FOREIGN KEY (score_id) REFERENCES resume_scores(id)")
    op.execute("DROP INDEX IF EXISTS resumes_one_current")
    op.execute("ALTER TABLE resumes DROP COLUMN IF EXISTS file_name")
    op.execute("ALTER TABLE resumes DROP COLUMN IF EXISTS label")
