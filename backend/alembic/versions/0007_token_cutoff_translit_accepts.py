"""Access tokens end at logout and password reset (users.tokens_valid_from). Learned transliterations count distinct
students (translit_accepts), so one account cannot push its own text in front of everyone.

Revision ID: 0007_token_cutoff_translit
Revises: 0006_profile_auth_guidance
"""
from alembic import op

revision = "0007_token_cutoff_translit"
down_revision = "0006_profile_auth_guidance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN tokens_valid_from timestamptz")
    op.execute("""
CREATE TABLE translit_accepts (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    override_id uuid NOT NULL REFERENCES translit_overrides(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, override_id)
)""")
    # Earlier counts were taps, not students, and could be inflated by one account.
    op.execute("UPDATE translit_overrides SET hit_count = 0 WHERE source = 'user_accepted'")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS translit_accepts")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS tokens_valid_from")
