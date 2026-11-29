"""Esquema SQLite independiente para recuerdos personales básicos."""

from atlas.adapters.sqlite.database import SQLiteMigration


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

PERSONAL_MEMORY_MIGRATIONS = (PERSONAL_MEMORY_SCHEMA_V1,)
