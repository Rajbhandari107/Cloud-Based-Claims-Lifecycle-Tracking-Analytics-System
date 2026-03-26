-- Claims Analytics System - Database Schema
-- SQLite database schema for storing claim events and processed claim data

-- ============================================================
-- TABLE: events
-- Stores all raw lifecycle events as they arrive from the producer
-- ============================================================
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id    TEXT    NOT NULL,
    event_type  TEXT    NOT NULL,   -- CLAIM_CREATED | CLAIM_REVIEW | CLAIM_APPROVED | CLAIM_REJECTED | CLAIM_SETTLED
    timestamp   TEXT    NOT NULL    -- ISO 8601 format: YYYY-MM-DDTHH:MM:SS
);

-- ============================================================
-- TABLE: claims
-- Processed / aggregated view of each claim's lifecycle
-- Populated by the ETL processor (processor/process.py)
-- ============================================================
CREATE TABLE IF NOT EXISTS claims (
    claim_id        TEXT    PRIMARY KEY,
    status          TEXT    NOT NULL,   -- PENDING | APPROVED | REJECTED | SETTLED
    created_time    TEXT,               -- Timestamp of CLAIM_CREATED event
    settled_time    TEXT                -- Timestamp of CLAIM_SETTLED event (NULL if not yet settled)
);
