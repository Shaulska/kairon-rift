-- Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
-- SPDX-License-Identifier: AGPL-3.0-only
-- Hosted multi-tenant authority, session, audit, and operational tables.
-- Layered alongside unified public.rift_* tables with zero parallel series engines.

CREATE SCHEMA IF NOT EXISTS hosted;

CREATE TABLE IF NOT EXISTS hosted.release (
    singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    environment TEXT NOT NULL CHECK (environment IN ('test', 'staging', 'production')),
    installation TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    build TEXT NOT NULL,
    ready BOOLEAN NOT NULL DEFAULT FALSE,
    worker_at TIMESTAMPTZ,
    backup_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS hosted.teams (
    team_id TEXT PRIMARY KEY,
    team_label TEXT NOT NULL,
    organization_id TEXT NOT NULL,
    organization_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hosted.accounts (
    uid TEXT PRIMARY KEY REFERENCES public.rift_users(user_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hosted.members (
    id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL REFERENCES hosted.teams(team_id),
    uid TEXT NOT NULL REFERENCES hosted.accounts(uid),
    role TEXT CHECK (role IS NULL OR role IN ('COACH', 'ANALYST', 'VIEWER')),
    grants TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REMOVED')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (
        (role IS NULL AND grants = ARRAY['MEMBERSHIP_ADMIN']::TEXT[])
        OR (role = 'COACH' AND grants <@ ARRAY['EXPORT_STAFF', 'EXPORT_PLAYERS', 'MEMBERSHIP_ADMIN']::TEXT[])
        OR (role IN ('ANALYST', 'VIEWER') AND cardinality(grants) = 0)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS one_hosted_membership
    ON hosted.members (team_id, uid)
    WHERE status <> 'REMOVED';

CREATE TABLE IF NOT EXISTS hosted.tickets (
    id TEXT PRIMARY KEY,
    fingerprint TEXT UNIQUE NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('INVITE', 'RECOVER')),
    email TEXT NOT NULL,
    team_id TEXT REFERENCES hosted.teams(team_id),
    role TEXT CHECK (role IS NULL OR role IN ('COACH', 'ANALYST', 'VIEWER')),
    grants TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    expires_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'EXPIRED', 'REPLACED', 'CANCELLED')),
    issuer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (
        kind = 'RECOVER'
        OR (
            team_id IS NOT NULL
            AND (
                (role IS NULL AND grants = ARRAY['MEMBERSHIP_ADMIN']::TEXT[])
                OR (role = 'COACH' AND grants <@ ARRAY['EXPORT_STAFF', 'EXPORT_PLAYERS', 'MEMBERSHIP_ADMIN']::TEXT[])
                OR (role IN ('ANALYST', 'VIEWER') AND cardinality(grants) = 0)
            )
        )
    )
);

CREATE TABLE IF NOT EXISTS hosted.sessions (
    id TEXT PRIMARY KEY,
    fingerprint TEXT UNIQUE NOT NULL,
    uid TEXT NOT NULL REFERENCES hosted.accounts(uid),
    member TEXT NOT NULL REFERENCES hosted.members(id),
    selection TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS hosted_sessions_uid_idx ON hosted.sessions (uid);
CREATE INDEX IF NOT EXISTS hosted_sessions_member_idx ON hosted.sessions (member);

CREATE TABLE IF NOT EXISTS hosted.audit (
    seq BIGSERIAL PRIMARY KEY,
    at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    action TEXT NOT NULL,
    actor TEXT,
    team_id TEXT,
    request_id TEXT,
    method TEXT,
    path TEXT,
    status INTEGER,
    ref_hash TEXT NOT NULL,
    detail JSONB NOT NULL DEFAULT '{}'::JSONB
);

CREATE TABLE IF NOT EXISTS hosted.audit_checkpoints (
    seq BIGINT PRIMARY KEY,
    at TIMESTAMPTZ NOT NULL,
    ref_hash TEXT NOT NULL,
    retired_before TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS hosted.deleted (
    workspace TEXT PRIMARY KEY,
    team TEXT NOT NULL,
    at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hosted.incidents (
    id TEXT PRIMARY KEY,
    signal TEXT NOT NULL,
    opened TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ack TIMESTAMPTZ,
    operator TEXT,
    closed TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS one_open_hosted_incident
    ON hosted.incidents (signal)
    WHERE closed IS NULL;

CREATE TABLE IF NOT EXISTS rift_copilot_quota (
    quota_scope TEXT NOT NULL,
    quota_day TEXT NOT NULL,
    used_count INTEGER NOT NULL DEFAULT 0 CHECK (used_count >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (quota_scope, quota_day)
);
