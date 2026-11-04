"""Full student profile, email verification and password reset, persisted AI guidance, interview practice,
readiness v2, and removal of the seeded demo jobs.

* users.email_verified_at; email_codes (hashed one-time codes for verify / reset, attempt-limited).
* student_profiles: personal, academic, technical, professional and career-preference fields. Lists of structured
  items (projects, internships, certifications ...) live in `details` (JSONB); `field_flags` marks fields that AI
  autofill could not verify so the UI asks the student to check them.
* skill_gap_analyses, career_recommendations: what the AI produced, per student, role and language (dashboard,
  counsellor and history read them back instead of regenerating).
* interview_attempts: mock-interview answers with their rating (interview preparation in readiness v2).
* readiness_configs v2 (see docs/SCORING_REVIEW.md for why v1 was replaced).
* Demo jobs: every posting from the "seed" source is deleted (applications on them too). Jobs now come only from
  FreeHire (and openings a placement officer posts for their own college).

Revision ID: 0006_profile_auth_guidance
Revises: 0005_job_meta
"""
from alembic import op

revision = "0006_profile_auth_guidance"
down_revision = "0005_job_meta"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN email_verified_at timestamptz")
    # Accounts that existed before verification was introduced (seeded demo accounts) count as verified.
    op.execute("UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL")
    op.execute("""
CREATE TABLE email_codes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose text NOT NULL CHECK (purpose IN ('verify', 'reset')),
    code_hash text NOT NULL,
    expires_at timestamptz NOT NULL,
    attempts smallint NOT NULL DEFAULT 0,
    used_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
)""")
    op.execute("CREATE INDEX email_codes_user_idx ON email_codes (user_id, purpose, created_at DESC)")

    for col, typ in (("phone", "text"), ("location", "text"), ("university", "text"), ("current_semester", "smallint"),
                     ("cgpa", "numeric(5,2)"), ("cgpa_scale", "numeric(5,2)"), ("backlogs", "smallint"),
                     ("job_type", "text"), ("profile_completed_at", "timestamptz")):
        op.execute(f"ALTER TABLE student_profiles ADD COLUMN {col} {typ}")
    op.execute("ALTER TABLE student_profiles ADD COLUMN details jsonb NOT NULL DEFAULT '{}'::jsonb")
    op.execute("ALTER TABLE student_profiles ADD COLUMN field_flags jsonb NOT NULL DEFAULT '{}'::jsonb")

    op.execute("""
CREATE TABLE skill_gap_analyses (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id uuid NOT NULL REFERENCES roles(id),
    score_id uuid REFERENCES resume_scores(id) ON DELETE SET NULL,
    lang lang_code NOT NULL,
    data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
)""")
    op.execute("CREATE INDEX skill_gap_user_idx ON skill_gap_analyses (user_id, role_id, created_at DESC)")
    op.execute("""
CREATE TABLE career_recommendations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lang lang_code NOT NULL,
    data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
)""")
    op.execute("CREATE INDEX career_recs_user_idx ON career_recommendations (user_id, created_at DESC)")
    op.execute("""
CREATE TABLE interview_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id uuid REFERENCES roles(id),
    lang lang_code NOT NULL,
    question text NOT NULL,
    answer text NOT NULL,
    rating smallint NOT NULL,
    feedback text,
    created_at timestamptz NOT NULL DEFAULT now()
)""")
    op.execute("CREATE INDEX interview_attempts_user_idx ON interview_attempts (user_id, created_at DESC)")

    op.execute("""
INSERT INTO readiness_configs (version, weights) VALUES
(2, '{"skill_compatibility": 0.30, "practical_experience": 0.20, "resume_quality": 0.15, "academics": 0.10,
      "interview_preparation": 0.10, "market_fit": 0.15}'::jsonb)
ON CONFLICT (version) DO NOTHING""")

    # Remove the seeded demo postings: no demo job may be shown as an opportunity.
    op.execute("""
WITH seed AS (SELECT j.id FROM jobs j JOIN job_sources s ON s.id = j.source_id WHERE s.name = 'seed')
DELETE FROM applications WHERE job_id IN (SELECT id FROM seed)""")
    op.execute("""
UPDATE outreach_drafts SET job_id = NULL
WHERE job_id IN (SELECT j.id FROM jobs j JOIN job_sources s ON s.id = j.source_id WHERE s.name = 'seed')""")
    op.execute("""
UPDATE resume_scores SET job_id = NULL
WHERE job_id IN (SELECT j.id FROM jobs j JOIN job_sources s ON s.id = j.source_id WHERE s.name = 'seed')""")
    op.execute("DELETE FROM jobs WHERE source_id IN (SELECT id FROM job_sources WHERE name = 'seed')")


def downgrade() -> None:
    op.execute("DELETE FROM readiness_configs WHERE version = 2")
    op.execute("DROP TABLE IF EXISTS interview_attempts")
    op.execute("DROP TABLE IF EXISTS career_recommendations")
    op.execute("DROP TABLE IF EXISTS skill_gap_analyses")
    for col in ("phone", "location", "university", "current_semester", "cgpa", "cgpa_scale", "backlogs", "job_type",
                "profile_completed_at", "details", "field_flags"):
        op.execute(f"ALTER TABLE student_profiles DROP COLUMN IF EXISTS {col}")
    op.execute("DROP TABLE IF EXISTS email_codes")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS email_verified_at")
