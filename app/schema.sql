-- Metashelf Data Catalog schema (SQLite).
-- Applied idempotently at boot by app.db.init_schema().

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    email         TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0 CHECK (is_admin IN (0, 1)),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY,
    token      TEXT UNIQUE NOT NULL,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS ix_sessions_token ON sessions(token);

CREATE TABLE IF NOT EXISTS tags (
    id         INTEGER PRIMARY KEY,
    name       TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS glossary_terms (
    id         INTEGER PRIMARY KEY,
    term       TEXT NOT NULL COLLATE NOCASE UNIQUE,
    definition TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_glossary_terms_creator ON glossary_terms(created_by);

CREATE TABLE IF NOT EXISTS datasets (
    id          INTEGER PRIMARY KEY,
    slug        TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    owner_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    query_count INTEGER NOT NULL DEFAULT 0 CHECK (query_count >= 0),
    archived_at TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_datasets_owner ON datasets(owner_id);
CREATE INDEX IF NOT EXISTS ix_datasets_popularity
    ON datasets(query_count DESC, created_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS query_events (
    id          INTEGER PRIMARY KEY,
    dataset_id  INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    occurred_at TEXT NOT NULL,
    source      TEXT NOT NULL DEFAULT 'warehouse'
                CHECK (source IN ('warehouse', 'bi', 'notebook', 'api')),
    query_count INTEGER NOT NULL DEFAULT 1 CHECK (query_count >= 0)
);
CREATE INDEX IF NOT EXISTS ix_query_events_dataset
    ON query_events(dataset_id, occurred_at DESC);

CREATE TABLE IF NOT EXISTS dataset_columns (
    id          INTEGER PRIMARY KEY,
    dataset_id  INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    data_type   TEXT NOT NULL CHECK (
        data_type IN ('string', 'integer', 'float', 'boolean', 'date', 'timestamp', 'json')
    ),
    nullable    INTEGER NOT NULL DEFAULT 1 CHECK (nullable IN (0, 1)),
    description TEXT NOT NULL DEFAULT '',
    ordinal     INTEGER NOT NULL,
    UNIQUE (dataset_id, name)
);
CREATE INDEX IF NOT EXISTS ix_dataset_columns_dataset ON dataset_columns(dataset_id, ordinal);

CREATE TABLE IF NOT EXISTS dataset_tags (
    dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    tag_id     INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (dataset_id, tag_id)
);
CREATE INDEX IF NOT EXISTS ix_dataset_tags_tag ON dataset_tags(tag_id);

CREATE TABLE IF NOT EXISTS dataset_glossary_terms (
    dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    term_id    INTEGER NOT NULL REFERENCES glossary_terms(id) ON DELETE CASCADE,
    PRIMARY KEY (dataset_id, term_id)
);
CREATE INDEX IF NOT EXISTS ix_dataset_terms_term ON dataset_glossary_terms(term_id);

CREATE TABLE IF NOT EXISTS ownership_requests (
    id           INTEGER PRIMARY KEY,
    dataset_id   INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    requester_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message      TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at   TEXT NOT NULL,
    decided_at   TEXT,
    decided_by   INTEGER REFERENCES users(id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_ownership_requests_open
    ON ownership_requests(dataset_id, requester_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS ix_ownership_requests_dataset ON ownership_requests(dataset_id);
CREATE INDEX IF NOT EXISTS ix_ownership_requests_requester ON ownership_requests(requester_id);
CREATE INDEX IF NOT EXISTS ix_ownership_requests_status ON ownership_requests(status);


-- Read-only projections so every query in app/repository is a single static
-- statement (no query text is ever assembled from caller input).

CREATE VIEW IF NOT EXISTS dataset_overview AS
SELECT d.id, d.slug, d.name, d.description, d.owner_id, d.query_count,
       d.archived_at, d.created_at, d.updated_at,
       u.display_name AS owner_name, u.email AS owner_email,
       (SELECT COUNT(*) FROM dataset_columns c WHERE c.dataset_id = d.id) AS column_count
FROM datasets d
JOIN users u ON u.id = d.owner_id;

CREATE VIEW IF NOT EXISTS ownership_request_overview AS
SELECT r.id, r.dataset_id, r.requester_id, r.message, r.status,
       r.created_at, r.decided_at, r.decided_by,
       d.slug AS dataset_slug, d.name AS dataset_name, d.owner_id AS dataset_owner_id,
       owner.display_name AS owner_name,
       requester.display_name AS requester_name, requester.email AS requester_email,
       decider.display_name AS decider_name
FROM ownership_requests r
JOIN datasets d ON d.id = r.dataset_id
JOIN users owner ON owner.id = d.owner_id
JOIN users requester ON requester.id = r.requester_id
LEFT JOIN users decider ON decider.id = r.decided_by;
