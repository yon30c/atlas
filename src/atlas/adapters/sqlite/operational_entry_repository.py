"""Repositorio SQLite de tareas y eventos personales."""
from datetime import datetime, timezone
import sqlite3
from atlas.adapters.sqlite.database import SQLiteDatabase
from atlas.adapters.sqlite.personal_memory_migrations import PERSONAL_MEMORY_MIGRATIONS
from atlas.core.errors import ContractError
from atlas.personal_memory.operational_models import OperationalEntry

def _stamp(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ContractError("timestamp debe incluir zona horaria")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

def _date(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)

class SQLiteOperationalEntryRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        if not isinstance(database, SQLiteDatabase): raise ContractError("database debe ser SQLiteDatabase")
        self._database = database

    def initialize(self) -> None:
        self._database.apply_migrations(PERSONAL_MEMORY_MIGRATIONS)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> OperationalEntry:
        return OperationalEntry(row["entry_id"], row["kind"], row["title"], row["description"],
            row["status"], _date(row["starts_at"]), _date(row["ends_at"]), _date(row["due_at"]),
            row["location"], _date(row["created_at"]), _date(row["updated_at"]))

    def create(self, entry: OperationalEntry) -> OperationalEntry:
        if not isinstance(entry, OperationalEntry): raise ContractError("entry debe ser OperationalEntry")
        with self._database.unit_of_work() as unit:
            db = unit._connection_for(self._database)
            db.execute("""INSERT INTO operational_entries
                (entry_id,kind,title,description,status,starts_at,ends_at,due_at,location,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (entry.entry_id,entry.kind,entry.title,entry.description,entry.status,
                 None if entry.starts_at is None else _stamp(entry.starts_at),
                 None if entry.ends_at is None else _stamp(entry.ends_at),
                 None if entry.due_at is None else _stamp(entry.due_at),entry.location,
                 _stamp(entry.created_at),_stamp(entry.updated_at)))
        return entry

    def get(self, entry_id: str) -> OperationalEntry | None:
        if not isinstance(entry_id,str) or not entry_id.strip(): raise ContractError("entry_id debe ser texto no vacío")
        with self._database.connection() as db:
            row=db.execute("SELECT * FROM operational_entries WHERE entry_id=?",(entry_id.strip(),)).fetchone()
        return None if row is None else self._from_row(row)

    def list(self, *, kind: str | None = None, status: str | None = None,
             from_at: datetime | None = None, until_at: datetime | None = None, limit: int = 50) -> tuple[OperationalEntry,...]:
        if kind is not None and kind not in {"task","event"}: raise ContractError("kind no válido")
        if status is not None and status not in {"open","completed","cancelled"}: raise ContractError("status no válido")
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=200: raise ContractError("limit debe estar entre 1 y 200")
        clauses, values=[],[]
        if kind is not None: clauses.append("kind=?"); values.append(kind)
        if status is not None: clauses.append("status=?"); values.append(status)
        if from_at is not None:
            clauses.append("((kind='event' AND starts_at>=?) OR (kind='task' AND due_at>=?))")
            values.extend((_stamp(from_at),_stamp(from_at)))
        if until_at is not None:
            clauses.append("((kind='event' AND starts_at<?) OR (kind='task' AND due_at<?))")
            values.extend((_stamp(until_at),_stamp(until_at)))
        where="" if not clauses else " WHERE "+" AND ".join(clauses)
        sql="SELECT * FROM operational_entries"+where+" ORDER BY COALESCE(starts_at,due_at,created_at) ASC,created_at ASC LIMIT ?"
        values.append(limit)
        with self._database.connection() as db: rows=db.execute(sql,tuple(values)).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def update(self, entry: OperationalEntry) -> OperationalEntry:
        if not isinstance(entry,OperationalEntry): raise ContractError("entry debe ser OperationalEntry")
        with self._database.unit_of_work() as unit:
            db=unit._connection_for(self._database)
            cursor=db.execute("""UPDATE operational_entries SET title=?,description=?,status=?,starts_at=?,
                ends_at=?,due_at=?,location=?,updated_at=? WHERE entry_id=?""",
                (entry.title,entry.description,entry.status,None if entry.starts_at is None else _stamp(entry.starts_at),
                 None if entry.ends_at is None else _stamp(entry.ends_at),None if entry.due_at is None else _stamp(entry.due_at),
                 entry.location,_stamp(entry.updated_at),entry.entry_id))
            if cursor.rowcount!=1: raise ContractError("registro operativo no encontrado")
        return entry
