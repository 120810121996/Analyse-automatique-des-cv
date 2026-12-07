-- Schéma PostgreSQL + pgvector de référence (inclut le support images + PDF multi-offres)
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS vector;

-- ───────── Utilisateurs ─────────
CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           TEXT UNIQUE NOT NULL,
  password_hash   TEXT,
  full_name       TEXT,
  phone           TEXT,
  language        TEXT NOT NULL DEFAULT 'fr' CHECK (language IN ('fr','en')),
  plan            TEXT NOT NULL DEFAULT 'free' CHECK (plan IN ('free','premium')),
  consent_at      TIMESTAMPTZ NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at      TIMESTAMPTZ
);

-- ───────── Profil du candidat ─────────
CREATE TABLE profiles (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id            UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  headline           TEXT,
  summary            TEXT,
  city               TEXT,
  region             TEXT,
  years_experience   NUMERIC(4,1),
  highest_degree     TEXT,
  languages          JSONB NOT NULL DEFAULT '[]',
  mobility           BOOLEAN NOT NULL DEFAULT false,
  salary_expectation INTEGER,
  embedding          VECTOR(1024),
  version            INTEGER NOT NULL DEFAULT 1,
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id)
);

CREATE TABLE profile_experiences (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  profile_id  UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  title       TEXT NOT NULL,
  company     TEXT,
  start_date  DATE,
  end_date    DATE,
  description TEXT
);

CREATE TABLE profile_education (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  profile_id  UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  degree      TEXT NOT NULL,
  field       TEXT,
  school      TEXT,
  year        INTEGER
);

CREATE TABLE skills (
  id          SERIAL PRIMARY KEY,
  name        TEXT UNIQUE NOT NULL,
  aliases     TEXT[] NOT NULL DEFAULT '{}',
  embedding   VECTOR(1024)
);

CREATE TABLE profile_skills (
  profile_id  UUID REFERENCES profiles(id) ON DELETE CASCADE,
  skill_id    INTEGER REFERENCES skills(id) ON DELETE CASCADE,
  level       TEXT CHECK (level IN ('debutant','intermediaire','avance')),
  PRIMARY KEY (profile_id, skill_id)
);

-- ───────── Fichiers (Images + PDF) ─────────
CREATE TABLE files (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind              TEXT NOT NULL CHECK (kind IN ('job_image','cv')),
  storage_path      TEXT NOT NULL,
  mime_type         TEXT NOT NULL CHECK (mime_type IN ('image/png','image/jpeg','image/webp','application/pdf')),
  size_bytes        INTEGER NOT NULL,
  sha256            TEXT NOT NULL,
  page_count        SMALLINT,
  pdf_kind          TEXT CHECK (pdf_kind IN ('text','scanned','mixed')),
  processing_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (processing_status IN ('pending','processing','done','failed')),
  error_message     TEXT,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, sha256)
);

-- ───────── Offres d'emploi ─────────
CREATE TABLE job_postings (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id              UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  file_id              UUID REFERENCES files(id) ON DELETE SET NULL,
  source_type          TEXT NOT NULL DEFAULT 'image'
                       CHECK (source_type IN ('image','pdf_text','pdf_scanned','text')),
  source_pages         INTEGER[],
  item_index           SMALLINT NOT NULL DEFAULT 0,
  status               TEXT NOT NULL DEFAULT 'pending'
                       CHECK (status IN ('pending','processing','extracted','needs_review','failed')),
  title                TEXT,
  employer             TEXT,
  location             TEXT,
  contract_type        TEXT,
  min_degree           TEXT,
  min_experience_years NUMERIC(4,1),
  languages_required   JSONB NOT NULL DEFAULT '[]',
  missions             TEXT[] NOT NULL DEFAULT '{}',
  requirements         TEXT[] NOT NULL DEFAULT '{}',
  deadline             DATE,
  contact              JSONB NOT NULL DEFAULT '{}',
  apply_instructions   TEXT,
  raw_text             TEXT,
  extracted_json       JSONB,
  confidence           NUMERIC(3,2),
  model_version        TEXT,
  embedding            VECTOR(1024),
  error_message        TEXT,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE job_posting_skills (
  job_posting_id UUID REFERENCES job_postings(id) ON DELETE CASCADE,
  skill_id       INTEGER REFERENCES skills(id) ON DELETE CASCADE,
  required       BOOLEAN NOT NULL DEFAULT true,
  PRIMARY KEY (job_posting_id, skill_id)
);

CREATE TABLE extraction_corrections (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_posting_id  UUID NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
  field           TEXT NOT NULL,
  model_value     JSONB,
  corrected_value JSONB,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ───────── Matching ─────────
CREATE TABLE matches (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  job_posting_id  UUID NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
  profile_version INTEGER NOT NULL,
  status          TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending','done','failed')),
  verdict         TEXT CHECK (verdict IN ('bon','partiel','faible')),
  score           SMALLINT CHECK (score BETWEEN 0 AND 100),
  hard_checks     JSONB,
  skills_matched  JSONB,
  skills_missing  JSONB,
  strengths       TEXT[] NOT NULL DEFAULT '{}',
  gaps            TEXT[] NOT NULL DEFAULT '{}',
  advice          TEXT[] NOT NULL DEFAULT '{}',
  llm_model       TEXT,
  error_message   TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, job_posting_id, profile_version)
);

-- ───────── Suivi des candidatures ─────────
CREATE TABLE applications (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  job_posting_id  UUID NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
  status          TEXT NOT NULL DEFAULT 'to_apply'
                  CHECK (status IN ('to_apply','applied','interview','offer','rejected','abandoned')),
  applied_at      DATE,
  notes           TEXT,
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, job_posting_id)
);

-- ───────── Documents générés ─────────
CREATE TABLE generated_documents (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  job_posting_id  UUID NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
  kind            TEXT NOT NULL CHECK (kind IN ('cover_letter','cv_tips')),
  content         TEXT NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ───────── Quotas et audit ─────────
CREATE TABLE usage_events (
  id          BIGSERIAL PRIMARY KEY,
  user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  event       TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ───────── Index ─────────
CREATE INDEX idx_jobs_user      ON job_postings(user_id, created_at DESC);
CREATE INDEX idx_jobs_file      ON job_postings(file_id) WHERE file_id IS NOT NULL;
CREATE INDEX idx_jobs_deadline  ON job_postings(deadline) WHERE deadline IS NOT NULL;
CREATE INDEX idx_matches_user   ON matches(user_id, created_at DESC);
CREATE INDEX idx_usage_user_day ON usage_events(user_id, created_at);
CREATE INDEX idx_job_emb ON job_postings USING hnsw (embedding vector_cosine_ops);
