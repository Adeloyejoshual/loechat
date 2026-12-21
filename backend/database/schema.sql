CREATE SCHEMA IF NOT EXISTS loechat;

CREATE TABLE IF NOT EXISTS loechat.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(120) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email_verified BOOLEAN NOT NULL DEFAULT false,
    account_status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (account_status IN ('active', 'suspended', 'deleted')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS loechat.auth_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES loechat.users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS loechat.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES loechat.users(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL DEFAULT 'New chat',
    is_archived BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES loechat.conversations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES loechat.users(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS loechat.user_memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES loechat.users(id) ON DELETE CASCADE,
    memory_type VARCHAR(40) NOT NULL DEFAULT 'general',
    content TEXT NOT NULL,
    source VARCHAR(40) NOT NULL DEFAULT 'conversation',
    importance DECIMAL(3,2) NOT NULL DEFAULT 0.50
        CHECK (importance >= 0 AND importance <= 1),
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS auth_sessions_user_id_idx
    ON loechat.auth_sessions (user_id);

CREATE INDEX IF NOT EXISTS auth_sessions_expiry_idx
    ON loechat.auth_sessions (expires_at);

CREATE INDEX IF NOT EXISTS conversations_user_updated_idx
    ON loechat.conversations (user_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS messages_conversation_created_idx
    ON loechat.messages (conversation_id, created_at ASC);

CREATE INDEX IF NOT EXISTS messages_user_created_idx
    ON loechat.messages (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS user_memories_user_active_idx
    ON loechat.user_memories (user_id, is_active, importance DESC);
