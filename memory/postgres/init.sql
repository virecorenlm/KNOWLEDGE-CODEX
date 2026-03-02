-- ═══════════════════════════════════════════════════════════════════
--  Knowledge-Codex — PostgreSQL Schema
-- ═══════════════════════════════════════════════════════════════════

-- Memory items — everything that gets ingested
CREATE TABLE IF NOT EXISTS memory_items (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source          TEXT NOT NULL,              -- file path, "terminal", "conversation", etc.
    source_type     TEXT NOT NULL,              -- pdf, md, txt, terminal, conversation
    content         TEXT NOT NULL,              -- raw text chunk
    summary         TEXT,                       -- AI-generated summary
    tags            TEXT[],                     -- AI-generated tags
    qdrant_id       TEXT,                       -- corresponding vector ID in Qdrant
    ingested_at     TIMESTAMPTZ DEFAULT NOW(),
    created_at      TIMESTAMPTZ,                -- original creation time of source
    metadata        JSONB DEFAULT '{}'
);

-- Thought connections — surfaced relationships between memory items
CREATE TABLE IF NOT EXISTS connections (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id       UUID REFERENCES memory_items(id) ON DELETE CASCADE,
    target_id       UUID REFERENCES memory_items(id) ON DELETE CASCADE,
    similarity      FLOAT NOT NULL,             -- 0.0 - 1.0
    connection_type TEXT DEFAULT 'semantic',    -- semantic, temporal, explicit
    surfaced_at     TIMESTAMPTZ DEFAULT NOW(),
    surfaced_by     TEXT DEFAULT 'system',      -- system, user, ai
    note            TEXT                        -- why this connection matters
);

-- Surface events — when Codex surfaced a connection to you
CREATE TABLE IF NOT EXISTS surface_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query           TEXT NOT NULL,              -- what triggered the surface
    surfaced_ids    UUID[],                     -- which memory_items were surfaced
    acknowledged    BOOLEAN DEFAULT FALSE,      -- did you see it?
    useful          BOOLEAN,                    -- did you find it useful? (feedback)
    surfaced_at     TIMESTAMPTZ DEFAULT NOW()
);

-- Timeline events — anything timestamped (terminal cmds, file edits, etc.)
CREATE TABLE IF NOT EXISTS timeline_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type      TEXT NOT NULL,              -- file_ingested, terminal_cmd, voice_query
    description     TEXT,
    memory_item_id  UUID REFERENCES memory_items(id) ON DELETE SET NULL,
    occurred_at     TIMESTAMPTZ NOT NULL,
    metadata        JSONB DEFAULT '{}'
);

-- Ingest log — track what's been processed
CREATE TABLE IF NOT EXISTS ingest_log (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    file_path       TEXT NOT NULL,
    file_hash       TEXT,                       -- sha256 — skip if already ingested
    status          TEXT DEFAULT 'pending',     -- pending, processing, done, failed
    error           TEXT,
    started_at      TIMESTAMPTZ DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_memory_source_type    ON memory_items(source_type);
CREATE INDEX IF NOT EXISTS idx_memory_ingested_at    ON memory_items(ingested_at);
CREATE INDEX IF NOT EXISTS idx_connections_source    ON connections(source_id);
CREATE INDEX IF NOT EXISTS idx_connections_target    ON connections(target_id);
CREATE INDEX IF NOT EXISTS idx_timeline_occurred_at  ON timeline_events(occurred_at);
CREATE INDEX IF NOT EXISTS idx_ingest_log_hash       ON ingest_log(file_hash);
CREATE INDEX IF NOT EXISTS idx_ingest_log_status     ON ingest_log(status);
