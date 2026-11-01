"""Initial Career Setu schema: extensions, enums and all hackathon tables (spec 10.3).

Revision ID: 0001_initial
Revises:
"""
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE = r"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;

CREATE TYPE lang_code AS ENUM ('as', 'en');
CREATE TYPE user_role AS ENUM ('student', 'placement_officer', 'admin');
CREATE TYPE app_stage AS ENUM ('saved','applied','screening','interview','offer','rejected');

CREATE TABLE institutions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name_en text NOT NULL,
  name_as text,
  district text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email citext UNIQUE NOT NULL,
  password_hash text NOT NULL,
  full_name text NOT NULL,
  role user_role NOT NULL DEFAULT 'student',
  preferred_lang lang_code NOT NULL DEFAULT 'en',
  institution_id uuid REFERENCES institutions(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz
);
CREATE INDEX users_full_name_trgm ON users USING gin (full_name gin_trgm_ops);

CREATE TABLE student_profiles (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  degree text,
  branch text,
  grad_year smallint,
  bio_text text,
  bio_lang lang_code,
  interests text[] DEFAULT '{}',
  target_role_ids uuid[] DEFAULT '{}',
  location_pref text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE consents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purpose text NOT NULL,
  granted boolean NOT NULL,
  policy_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX consents_user_purpose ON consents (user_id, purpose, created_at DESC);

CREATE TABLE refresh_tokens (
  jti_hash text PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  family text NOT NULL,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE resumes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  file_key text,
  raw_text text NOT NULL,
  parsed jsonb NOT NULL DEFAULT '{}',
  detected_lang lang_code,
  is_current boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX resumes_user_current ON resumes (user_id, is_current, created_at DESC);

CREATE TABLE skill_taxonomy (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name_en text UNIQUE NOT NULL,
  name_as text,
  category text,
  source text,
  resources jsonb NOT NULL DEFAULT '[]',
  embedding vector(768)
);

CREATE TABLE skill_aliases (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  skill_id uuid NOT NULL REFERENCES skill_taxonomy(id) ON DELETE CASCADE,
  alias text NOT NULL,
  script text NOT NULL,
  UNIQUE (skill_id, alias)
);
CREATE INDEX skill_aliases_trgm ON skill_aliases USING gin (alias gin_trgm_ops);
CREATE INDEX skill_aliases_lower ON skill_aliases (lower(alias));

CREATE TABLE resume_skills (
  resume_id uuid NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skill_taxonomy(id),
  evidence_line text,
  level smallint CHECK (level BETWEEN 1 AND 5),
  confirmed boolean NOT NULL DEFAULT false,
  PRIMARY KEY (resume_id, skill_id)
);

CREATE TABLE roles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title_en text NOT NULL,
  title_as text NOT NULL,
  role_family text NOT NULL,
  region text NOT NULL DEFAULT 'IN',
  config jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX roles_title_en_trgm ON roles USING gin (title_en gin_trgm_ops);
CREATE INDEX roles_title_as_trgm ON roles USING gin (title_as gin_trgm_ops);

CREATE TABLE role_skills (
  role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skill_taxonomy(id),
  weight numeric(4,3) NOT NULL,
  must_have boolean NOT NULL DEFAULT false,
  PRIMARY KEY (role_id, skill_id)
);

CREATE TABLE role_market_snapshots (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  role_id uuid NOT NULL REFERENCES roles(id),
  region text NOT NULL,
  window_start date NOT NULL,
  window_end date NOT NULL,
  sample_size integer NOT NULL,
  skills jsonb NOT NULL,
  confidence text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE scoring_configs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  role_family text NOT NULL,
  version integer NOT NULL,
  weights jsonb NOT NULL,
  UNIQUE (role_family, version)
);

CREATE TABLE resume_scores (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  resume_id uuid NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
  role_id uuid NOT NULL REFERENCES roles(id),
  job_id uuid,
  snapshot_id uuid REFERENCES role_market_snapshots(id),
  config_id uuid NOT NULL REFERENCES scoring_configs(id),
  total numeric(5,2) NOT NULL CHECK (total BETWEEN 0 AND 100),
  components jsonb NOT NULL,
  top_fixes jsonb NOT NULL,
  explanation_as text,
  explanation_en text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX resume_scores_resume ON resume_scores (resume_id, created_at DESC);

CREATE TABLE roadmaps (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role_id uuid NOT NULL REFERENCES roles(id),
  score_id uuid REFERENCES resume_scores(id),
  lang lang_code NOT NULL,
  gaps jsonb NOT NULL,
  plan jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE chat_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lang lang_code NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE chat_messages (
  id bigserial PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
  sender text NOT NULL CHECK (sender IN ('user','assistant')),
  content text NOT NULL,
  lang lang_code NOT NULL,
  drift_flag boolean NOT NULL DEFAULT false,
  meta jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE companies (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  website text,
  is_assam boolean NOT NULL DEFAULT false
);

CREATE TABLE job_sources (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  tier smallint NOT NULL,
  terms_url text,
  rate_limit jsonb
);

CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id uuid NOT NULL REFERENCES job_sources(id),
  company_id uuid REFERENCES companies(id),
  role_id uuid REFERENCES roles(id),
  institution_id uuid REFERENCES institutions(id),
  title text NOT NULL,
  location text,
  description text NOT NULL,
  lang lang_code NOT NULL DEFAULT 'en',
  original_url text NOT NULL,
  dedupe_hash text UNIQUE NOT NULL,
  posted_at timestamptz,
  fetched_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz,
  is_live boolean NOT NULL DEFAULT true,
  embedding vector(768)
);
CREATE INDEX jobs_embedding_hnsw ON jobs USING hnsw (embedding vector_cosine_ops);
CREATE INDEX jobs_live_posted ON jobs (is_live, posted_at DESC);

CREATE TABLE job_skills (
  job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  skill_id uuid NOT NULL REFERENCES skill_taxonomy(id),
  must_have boolean NOT NULL DEFAULT false,
  PRIMARY KEY (job_id, skill_id)
);

CREATE TABLE applications (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  job_id uuid NOT NULL REFERENCES jobs(id),
  stage app_stage NOT NULL DEFAULT 'saved',
  notes text,
  deadline date,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, job_id)
);

CREATE TABLE outreach_drafts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  job_id uuid REFERENCES jobs(id),
  draft_type text NOT NULL,
  lang lang_code NOT NULL,
  body text NOT NULL,
  claims jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE translit_overrides (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  roman text NOT NULL,
  assamese text NOT NULL,
  source text NOT NULL DEFAULT 'curated',
  hit_count integer NOT NULL DEFAULT 0,
  UNIQUE (roman, assamese)
);
CREATE INDEX translit_overrides_roman ON translit_overrides (lower(roman));

CREATE TABLE audit_log (
  id bigserial PRIMARY KEY,
  actor_id uuid REFERENCES users(id),
  action text NOT NULL,
  target text,
  meta jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_log_action ON audit_log (action, created_at DESC);

CREATE TABLE llm_cache (
  key text PRIMARY KEY,
  task text NOT NULL,
  output jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE llm_calls (
  id bigserial PRIMARY KEY,
  user_id uuid,
  task text NOT NULL,
  provider text NOT NULL,
  model text,
  lang text,
  prompt_version text,
  input_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  latency_ms integer NOT NULL DEFAULT 0,
  cache_hit boolean NOT NULL DEFAULT false,
  outcome text NOT NULL,
  drift_flag boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
"""

TABLES = [
    "llm_calls", "llm_cache", "audit_log", "translit_overrides", "outreach_drafts", "applications", "job_skills",
    "jobs", "job_sources", "companies", "chat_messages", "chat_sessions", "roadmaps", "resume_scores",
    "scoring_configs", "role_market_snapshots", "role_skills", "roles", "resume_skills", "skill_aliases",
    "skill_taxonomy", "resumes", "refresh_tokens", "consents", "student_profiles", "users", "institutions",
]


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    for t in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
    for t in ("app_stage", "user_role", "lang_code"):
        op.execute(f"DROP TYPE IF EXISTS {t}")
