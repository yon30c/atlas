"""Persistencia SQLite de recuerdos personales básicos."""

from datetime import datetime, timezone
import sqlite3

from atlas.adapters.sqlite.database import SQLiteDatabase
from atlas.adapters.sqlite.personal_memory_migrations import PERSONAL_MEMORY_MIGRATIONS
from atlas.core.errors import ContractError, NotFoundError
from atlas.personal_memory.models import PersonalMemoryEntry


def _utc_text(value: datetime) -> str:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() != timezone.utc.utcoffset(value)
    ):
        raise ContractError("datetime debe estar en UTC")
    return value.isoformat(timespec="microseconds")


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ContractError("timestamp SQLite no está en UTC")
    return parsed


class SQLitePersonalMemoryRepository:
    """Repositorio de recuerdos, separado de conversaciones y del Memory Engine."""

    def __init__(self, database: SQLiteDatabase) -> None:
        if not isinstance(database, SQLiteDatabase):
            raise ContractError("database debe ser SQLiteDatabase")
        self._database = database

    def initialize(self) -> None:
        self._database.apply_migrations(PERSONAL_MEMORY_MIGRATIONS)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> PersonalMemoryEntry:
        return PersonalMemoryEntry(
            memory_id=row["memory_id"],
            content=row["content"],
            created_at=_parse_utc(row["created_at"]),
        )

    def create(self, entry: PersonalMemoryEntry) -> PersonalMemoryEntry:
        if not isinstance(entry, PersonalMemoryEntry):
            raise ContractError("entry debe ser PersonalMemoryEntry")
        try:
            with self._database.unit_of_work() as unit:
                connection = unit._connection_for(self._database)
                connection.execute(
                    """INSERT INTO personal_memory_entries
                    (memory_id, content, created_at) VALUES (?, ?, ?)""",
                    (entry.memory_id, entry.content, _utc_text(entry.created_at)),
                )
        except sqlite3.IntegrityError as exc:
            raise ContractError("el recuerdo viola la unicidad o el esquema") from exc
        return entry

    def list(
        self, *, query: str | None = None, limit: int = 50
    ) -> tuple[PersonalMemoryEntry, ...]:
        if query is not None and (
            not isinstance(query, str) or not query.strip()
        ):
            raise ContractError("query debe ser None o una cadena no vacía")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ContractError("limit debe ser un entero entre 1 y 200")
        sql = "SELECT memory_id, content, created_at FROM personal_memory_entries"
        parameters: tuple[object, ...] = ()
        if query is not None:
            sql += " WHERE instr(lower(content), lower(?)) > 0"
            parameters = (query.strip(),)
        sql += " ORDER BY created_at DESC, memory_id LIMIT ?"
        parameters += (limit,)
        with self._database.connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def delete(self, memory_id: str) -> None:
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ContractError("memory_id debe ser una cadena no vacía")
        with self._database.unit_of_work() as unit:
            connection = unit._connection_for(self._database)
            cursor = connection.execute(
                "DELETE FROM personal_memory_entries WHERE memory_id = ?",
                (memory_id.strip(),),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("recuerdo personal no encontrado")
