-- LoeChat knowledge memory v1. Idempotent PostgreSQL-compatible DDL.
-- Existing schema is retained; this migration adds versioned public knowledge only.
CREATE SCHEMA IF NOT EXISTS loechat;

CREATE TABLE IF NOT EXISTS loechat.knowledge_admins (
    user_id UUID PRIMARY KEY REFERENCES loechat.users(id) ON DELETE CASCADE,
    granted_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.knowledge_source_policies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hostname VARCHAR(253) NOT NULL UNIQUE,
    source_license VARCHAR(160) NOT NULL,
    license_evidence_url VARCHAR(2048) NOT NULL,
    attribution VARCHAR(1000),
    storage_allowed BOOLEAN NOT NULL DEFAULT false,
    training_allowed BOOLEAN NOT NULL DEFAULT false,
    verification_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('pending', 'verified', 'rejected')),
    trust_score INT NOT NULL DEFAULT 50 CHECK (trust_score BETWEEN 0 AND 100),
    default_review_interval_days INT NOT NULL DEFAULT 90
        CHECK (default_review_interval_days BETWEEN 1 AND 3650),
    created_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    verified_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.knowledge_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_key VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(300) NOT NULL,
    topic VARCHAR(300) NOT NULL,
    category VARCHAR(64) NOT NULL,
    language VARCHAR(12) NOT NULL DEFAULT 'en' CHECK (language = 'en'),
    record_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (record_status IN ('pending', 'approved', 'disputed', 'stale', 'rejected', 'retired')),
    active_version INT,
    review_interval_days INT NOT NULL DEFAULT 90
        CHECK (review_interval_days BETWEEN 1 AND 3650),
    next_review_at TIMESTAMPTZ,
    created_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    approved_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.knowledge_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id UUID NOT NULL REFERENCES loechat.knowledge_records(id) ON DELETE RESTRICT,
    version_number INT NOT NULL CHECK (version_number > 0),
    original_question VARCHAR(2000) NOT NULL,
    retrieved_content TEXT NOT NULL,
    concise_summary VARCHAR(4000) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    source_url VARCHAR(2048) NOT NULL,
    source_title VARCHAR(500) NOT NULL,
    source_domain VARCHAR(253) NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_verified_at TIMESTAMPTZ,
    source_license VARCHAR(160),
    license_evidence_url VARCHAR(2048),
    attribution VARCHAR(1000),
    usage_permission VARCHAR(32) NOT NULL DEFAULT 'unknown'
        CHECK (usage_permission IN ('unknown', 'retrieval_only', 'storage_allowed', 'training_allowed')),
    verification_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('pending', 'corroborated', 'verified', 'disputed', 'rejected')),
    training_eligible BOOLEAN NOT NULL DEFAULT false,
    evidence JSONB NOT NULL DEFAULT '[]'::JSONB,
    previous_version_id UUID REFERENCES loechat.knowledge_versions(id) ON DELETE RESTRICT,
    change_reason VARCHAR(2000),
    created_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (record_id, version_number),
    UNIQUE (record_id, content_hash)
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'knowledge_active_version_fk'
          AND conrelid = 'loechat.knowledge_records'::regclass
    ) THEN
        ALTER TABLE loechat.knowledge_records
            ADD CONSTRAINT knowledge_active_version_fk
            FOREIGN KEY (id, active_version)
            REFERENCES loechat.knowledge_versions (record_id, version_number)
            ON DELETE RESTRICT;
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS loechat.knowledge_record_terms (
    record_id UUID NOT NULL REFERENCES loechat.knowledge_records(id) ON DELETE CASCADE,
    term VARCHAR(80) NOT NULL,
    PRIMARY KEY (record_id, term)
);

CREATE TABLE IF NOT EXISTS loechat.knowledge_update_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id UUID REFERENCES loechat.knowledge_records(id) ON DELETE RESTRICT,
    candidate_title VARCHAR(500) NOT NULL,
    topic VARCHAR(300),
    category VARCHAR(64),
    language VARCHAR(12) NOT NULL DEFAULT 'en' CHECK (language = 'en'),
    candidate_content TEXT,
    concise_summary TEXT,
    content_hash VARCHAR(64) NOT NULL,
    source_url VARCHAR(2048) NOT NULL,
    source_title VARCHAR(500) NOT NULL,
    source_domain VARCHAR(253) NOT NULL,
    source_policy_id UUID REFERENCES loechat.knowledge_source_policies(id) ON DELETE SET NULL,
    source_license VARCHAR(160),
    license_evidence_url VARCHAR(2048),
    attribution VARCHAR(1000),
    usage_permission VARCHAR(32) NOT NULL DEFAULT 'unknown'
        CHECK (usage_permission IN ('unknown', 'retrieval_only', 'storage_allowed', 'training_allowed')),
    candidate_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (candidate_status IN ('pending', 'license_pending', 'corroboration_pending', 'conflict', 'approved', 'rejected')),
    conflict_details JSONB NOT NULL DEFAULT '[]'::JSONB,
    evidence JSONB NOT NULL DEFAULT '[]'::JSONB,
    created_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    reviewed_by UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    review_note VARCHAR(2000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.knowledge_audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_user_id UUID REFERENCES loechat.users(id) ON DELETE SET NULL,
    action VARCHAR(64) NOT NULL,
    record_id UUID REFERENCES loechat.knowledge_records(id) ON DELETE SET NULL,
    version_id UUID REFERENCES loechat.knowledge_versions(id) ON DELETE SET NULL,
    update_id UUID REFERENCES loechat.knowledge_update_queue(id) ON DELETE SET NULL,
    detail JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS knowledge_records_status_freshness_idx
    ON loechat.knowledge_records (record_status, next_review_at);
CREATE INDEX IF NOT EXISTS knowledge_versions_record_version_idx
    ON loechat.knowledge_versions (record_id, version_number DESC);
CREATE INDEX IF NOT EXISTS knowledge_terms_term_record_idx
    ON loechat.knowledge_record_terms (term, record_id);
CREATE INDEX IF NOT EXISTS knowledge_updates_status_created_idx
    ON loechat.knowledge_update_queue (candidate_status, created_at DESC);
CREATE INDEX IF NOT EXISTS knowledge_audit_record_created_idx
    ON loechat.knowledge_audit_events (record_id, created_at DESC);
