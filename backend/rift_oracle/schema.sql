CREATE TABLE IF NOT EXISTS rift_copilot_quota (
    quota_scope TEXT NOT NULL,
    quota_day TEXT NOT NULL,
    used_count INTEGER NOT NULL DEFAULT 0 CHECK (used_count >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (quota_scope, quota_day)
);
