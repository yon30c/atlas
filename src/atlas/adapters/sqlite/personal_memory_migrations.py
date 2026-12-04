"""Esquema SQLite para recuerdos personales y agenda operativa local."""

from atlas.adapters.sqlite.database import SQLiteMigration


# Do not edit the SQL text of an applied migration: its checksum is durable.
PERSONAL_MEMORY_SCHEMA_V1 = SQLiteMigration(
    version=1,
    name="personal_memory_entries",
    sql="""
    CREATE TABLE personal_memory_entries (
        memory_id TEXT PRIMARY KEY CHECK (length(trim(memory_id)) > 0),
        content TEXT NOT NULL CHECK (
            length(trim(content)) BETWEEN 1 AND 4000
        ),
        created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0)
    );

    CREATE INDEX personal_memory_entries_created
        ON personal_memory_entries(created_at DESC, memory_id);
    """,
)

PERSONAL_OPERATIONAL_SCHEMA_V2 = SQLiteMigration(
    version=2,
    name="personal_operational_entries",
    sql="""
    CREATE TABLE operational_entries (
        entry_id TEXT PRIMARY KEY CHECK (length(trim(entry_id)) > 0),
        kind TEXT NOT NULL CHECK (kind IN ('task', 'event')),
        title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
        description TEXT NOT NULL DEFAULT '' CHECK (length(description) <= 2000),
        status TEXT NOT NULL CHECK (status IN ('open', 'completed', 'cancelled')),
        starts_at TEXT,
        ends_at TEXT,
        due_at TEXT,
        location TEXT NOT NULL DEFAULT '' CHECK (length(location) <= 300),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        CHECK (
            (kind = 'task' AND starts_at IS NULL AND ends_at IS NULL AND location = '')
            OR
            (kind = 'event' AND starts_at IS NOT NULL AND due_at IS NULL)
        ),
        CHECK (ends_at IS NULL OR starts_at IS NOT NULL),
        CHECK (ends_at IS NULL OR ends_at >= starts_at)
    );

    CREATE INDEX operational_entries_kind_status_due
        ON operational_entries(kind, status, due_at);
    CREATE INDEX operational_entries_kind_status_start
        ON operational_entries(kind, status, starts_at);
    """,
)

# Both adapters apply the same complete ordered migration history.
PERSONAL_MEMORY_MIGRATIONS = (
    PERSONAL_MEMORY_SCHEMA_V1,
    PERSONAL_OPERATIONAL_SCHEMA_V2,
)
