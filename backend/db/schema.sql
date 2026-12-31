-- =============================================================================
-- AI-Powered Fake News Detection System — PostgreSQL 16 Schema (Phase 1)
-- Aligned with SRS v1.0 Section 8 (Data Requirements and Database Design)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- -----------------------------------------------------------------------------
-- 1. USERS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(100) NOT NULL,
    email               VARCHAR(255) NOT NULL UNIQUE,
    password_hash       VARCHAR(255) NOT NULL,
    role                VARCHAR(20)  NOT NULL DEFAULT 'user'
                        CHECK (role IN ('user', 'admin')),
    status              VARCHAR(20)  NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'suspended')),
    preferred_language  VARCHAR(5)   NOT NULL DEFAULT 'en'
                        CHECK (preferred_language IN ('en', 'ta')),
    email_verified      BOOLEAN      NOT NULL DEFAULT FALSE,
    failed_login_count  INTEGER      NOT NULL DEFAULT 0,
    locked_until        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email_lower ON users (LOWER(email));
CREATE INDEX IF NOT EXISTS idx_users_role_status ON users (role, status);

-- -----------------------------------------------------------------------------
-- 2. AUTH TOKENS (rotating refresh, email verification, single-use reset)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash      CHAR(64)    NOT NULL UNIQUE,
    family_id       UUID        NOT NULL DEFAULT gen_random_uuid(),
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked         BOOLEAN     NOT NULL DEFAULT FALSE,
    replaced_by_id  UUID        REFERENCES refresh_tokens(id) ON DELETE SET NULL,
    user_agent      VARCHAR(255),
    ip_address      INET,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens (user_id, revoked);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires ON refresh_tokens (expires_at);

CREATE TABLE IF NOT EXISTS verification_tokens (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose     VARCHAR(20) NOT NULL CHECK (purpose IN ('email_verify', 'password_reset')),
    token_hash  CHAR(64)    NOT NULL UNIQUE,
    expires_at  TIMESTAMPTZ NOT NULL,
    used_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_verification_tokens_user ON verification_tokens (user_id, purpose);

-- -----------------------------------------------------------------------------
-- 3. TRUSTED & CATEGORIZED SOURCES (admin-managed, Appendix B)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sources (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(150) NOT NULL,
    domain          VARCHAR(255) NOT NULL UNIQUE,
    category        VARCHAR(20)  NOT NULL
                    CHECK (category IN ('official', 'news', 'fact_checker', 'academic', 'satire')),
    language        VARCHAR(10)  NOT NULL DEFAULT 'en'
                    CHECK (language IN ('en', 'ta', 'multi')),
    reliability_weight NUMERIC(3,2) NOT NULL DEFAULT 0.80
                    CHECK (reliability_weight >= 0.00 AND reliability_weight <= 1.00),
    justification   TEXT         NOT NULL,
    enabled         BOOLEAN      NOT NULL DEFAULT TRUE,
    updated_by      UUID         REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_sources_domain_enabled ON sources (LOWER(domain), enabled);
CREATE INDEX IF NOT EXISTS idx_sources_category ON sources (category);

-- -----------------------------------------------------------------------------
-- 4. SUBMISSIONS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS submissions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID         REFERENCES users(id) ON DELETE CASCADE, -- NULL for guests
    guest_token_hash CHAR(64),
    input_type      VARCHAR(10)  NOT NULL
                    CHECK (input_type IN ('headline', 'text', 'url', 'file')),
    url             TEXT,
    original_filename VARCHAR(255),
    title           TEXT,
    content         TEXT         NOT NULL,
    language        VARCHAR(12)  NOT NULL DEFAULT 'en'
                    CHECK (language IN ('en', 'ta', 'unsupported')),
    content_hash    CHAR(64)     NOT NULL,
    publisher       VARCHAR(255),
    author          VARCHAR(255),
    published_at    TIMESTAMPTZ,
    is_recirculated BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_submissions_user_created ON submissions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_submissions_content_hash ON submissions (content_hash);
CREATE INDEX IF NOT EXISTS idx_submissions_language ON submissions (language);

-- -----------------------------------------------------------------------------
-- 5. ANALYSES
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analyses (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    submission_id       UUID         NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    duplicate_of_id     UUID         REFERENCES analyses(id) ON DELETE SET NULL,
    status              VARCHAR(12)  NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued', 'processing', 'completed', 'partial', 'failed', 'cancelled')),
    current_stage       SMALLINT     NOT NULL DEFAULT 0 CHECK (current_stage BETWEEN 0 AND 5),
    stage_details       JSONB        NOT NULL DEFAULT '[]'::jsonb,
    verdict             VARCHAR(25)
                        CHECK (verdict IS NULL OR verdict IN (
                            'likely_credible',
                            'potentially_misleading',
                            'likely_false',
                            'unverified'
                        )),
    confidence          NUMERIC(5,2) CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 100)),
    classifier_signal   NUMERIC(5,4),
    tags                TEXT[]       NOT NULL DEFAULT '{}',
    explanation         TEXT,
    missing_evidence    JSONB        NOT NULL DEFAULT '[]'::jsonb,
    sources_unavailable JSONB        NOT NULL DEFAULT '[]'::jsonb,
    error_message       TEXT,
    latency_ms          INTEGER,
    retry_count         SMALLINT     NOT NULL DEFAULT 0,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analyses_submission ON analyses (submission_id);
CREATE INDEX IF NOT EXISTS idx_analyses_status ON analyses (status);
CREATE INDEX IF NOT EXISTS idx_analyses_verdict_created ON analyses (verdict, created_at DESC);

-- -----------------------------------------------------------------------------
-- 6. CLAIMS & EVIDENCE
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS claims (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id       UUID         NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    claim_text        TEXT         NOT NULL,
    claim_order       SMALLINT     NOT NULL DEFAULT 1,
    check_worthiness  NUMERIC(4,3) NOT NULL DEFAULT 0.500
                      CHECK (check_worthiness >= 0.000 AND check_worthiness <= 1.000),
    status            VARCHAR(20)  NOT NULL DEFAULT 'unverified'
                      CHECK (status IN ('supported', 'contradicted', 'mixed', 'unverified')),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_claims_analysis ON claims (analysis_id, claim_order);

CREATE TABLE IF NOT EXISTS evidence (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id            UUID         NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    source_id           UUID         REFERENCES sources(id) ON DELETE SET NULL,
    provider            VARCHAR(32)  NOT NULL DEFAULT 'trusted_source', -- google_factcheck | search_api | trusted_source
    source_name         VARCHAR(255) NOT NULL,
    source_category     VARCHAR(20)  NOT NULL DEFAULT 'news',
    url                 TEXT         NOT NULL,
    title               TEXT         NOT NULL,
    excerpt             TEXT         NOT NULL,
    stance              VARCHAR(12)  NOT NULL
                        CHECK (stance IN ('supports', 'contradicts', 'unrelated')),
    similarity          NUMERIC(4,3) NOT NULL DEFAULT 0.000
                        CHECK (similarity >= 0.000 AND similarity <= 1.000),
    independence_group  CHAR(64),    -- hash of canonical origin story for dedup
    is_mock             BOOLEAN      NOT NULL DEFAULT FALSE,
    published_at        TIMESTAMPTZ,
    retrieved_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_evidence_claim ON evidence (claim_id);
CREATE INDEX IF NOT EXISTS idx_evidence_stance ON evidence (stance);

-- -----------------------------------------------------------------------------
-- 7. SHARE LINKS (revocable, anonymous public reports)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS share_links (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID        NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    created_by  UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  CHAR(64)    NOT NULL UNIQUE,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked     BOOLEAN     NOT NULL DEFAULT FALSE,
    revoked_at  TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_share_links_analysis ON share_links (analysis_id);

-- -----------------------------------------------------------------------------
-- 8. USER FEEDBACK / FLAGGED CONTENT (enters admin queue; never auto-trains)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id   UUID        NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    user_id       UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    issue_type    VARCHAR(20) NOT NULL
                  CHECK (issue_type IN ('verdict', 'claim', 'source', 'explanation', 'other')),
    reason        TEXT        NOT NULL,
    reference_url TEXT,
    status        VARCHAR(20) NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'accepted', 'dismissed')),
    reviewed_by   UUID        REFERENCES users(id) ON DELETE SET NULL,
    review_note   TEXT,
    reviewed_at   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_feedback_status_created ON feedback (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_feedback_analysis ON feedback (analysis_id);

-- -----------------------------------------------------------------------------
-- 9. MODEL VERSIONS & MANY-TO-MANY LINK TO ANALYSES
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS model_versions (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task        VARCHAR(40)  NOT NULL, -- classifier | claim_extraction | similarity | stance | calibration
    name        VARCHAR(120) NOT NULL,
    version     VARCHAR(40)  NOT NULL,
    language    VARCHAR(10)  NOT NULL DEFAULT 'multi', -- en | ta | multi
    dataset     VARCHAR(255),
    licence     VARCHAR(120),
    metrics     JSONB        NOT NULL DEFAULT '{}'::jsonb,
    active      BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (task, name, version)
);

CREATE TABLE IF NOT EXISTS analysis_model_versions (
    analysis_id      UUID NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    model_version_id UUID NOT NULL REFERENCES model_versions(id) ON DELETE RESTRICT,
    PRIMARY KEY (analysis_id, model_version_id)
);

-- -----------------------------------------------------------------------------
-- 10. IMMUTABLE AUDIT LOGS (FR-ADM-07)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id    UUID         REFERENCES users(id) ON DELETE SET NULL,
    action      VARCHAR(80)  NOT NULL,
    target_type VARCHAR(40),
    target_id   VARCHAR(100),
    metadata    JSONB        NOT NULL DEFAULT '{}'::jsonb,
    ip_address  INET,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor ON audit_logs (actor_id);

-- Enforce immutability at the database layer: forbid UPDATE and DELETE
CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only and cannot be modified or deleted';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION prevent_audit_log_mutation();
