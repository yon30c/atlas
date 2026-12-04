"""Casos de uso básicos para tareas y eventos personales."""
from dataclasses import replace
from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4
from atlas.core.errors import ContractError, NotFoundError
from atlas.personal_memory.operational_models import OperationalEntry

class OperationalEntryRepository(Protocol):
    def create(self, entry: OperationalEntry) -> OperationalEntry: ...
    def get(self, entry_id: str) -> OperationalEntry | None: ...
    def list(self, *, kind: str | None = None, status: str | None = None,
             from_at: datetime | None = None, until_at: datetime | None = None, limit: int = 50) -> tuple[OperationalEntry, ...]: ...
    def update(self, entry: OperationalEntry) -> OperationalEntry: ...

def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ContractError("la fecha debe incluir zona horaria u offset")
    return value.astimezone(timezone.utc)

class OperationalMemoryManager:
    def __init__(self, repository: OperationalEntryRepository, clock) -> None:
        if any(not callable(getattr(repository, name, None)) for name in ("create", "get", "list", "update")):
            raise ContractError("repository no implementa OperationalEntryRepository")
        if not callable(getattr(clock, "now", None)): raise ContractError("clock debe implementar now()")
        self._repository, self._clock = repository, clock

    def create_task(self, title: str, *, description: str = "", due_at: datetime | None = None) -> OperationalEntry:
        now = _utc(self._clock.now())
        entry = OperationalEntry(str(uuid4()), "task", title.strip() if isinstance(title, str) else title,
                                 description, "open", None, None, None if due_at is None else _utc(due_at),
                                 "", now, now)
        return self._repository.create(entry)

    def create_event(self, title: str, starts_at: datetime, *, ends_at: datetime | None = None,
                     location: str = "", description: str = "") -> OperationalEntry:
        now = _utc(self._clock.now())
        entry = OperationalEntry(str(uuid4()), "event", title.strip() if isinstance(title, str) else title,
                                 description, "open", _utc(starts_at),
                                 None if ends_at is None else _utc(ends_at), None,
                                 location.strip() if isinstance(location, str) else location, now, now)
        return self._repository.create(entry)

    def list(self, *, kind: str | None = None, status: str | None = None,
             from_at: datetime | None = None, until_at: datetime | None = None,
             limit: int = 50) -> tuple[OperationalEntry, ...]:
        normalized_from = None if from_at is None else _utc(from_at)
        normalized_until = None if until_at is None else _utc(until_at)
        if normalized_from is not None and normalized_until is not None and normalized_until <= normalized_from:
            raise ContractError("until_at debe ser posterior a from_at")
        return self._repository.list(kind=kind, status=status,
            from_at=normalized_from, until_at=normalized_until, limit=limit)

    def list_upcoming_events(self, *, limit: int = 50) -> tuple[OperationalEntry, ...]:
        return self.list(kind="event", status="open", from_at=_utc(self._clock.now()), limit=limit)

    def get(self, entry_id: str) -> OperationalEntry:
        entry = self._repository.get(entry_id)
        if entry is None: raise NotFoundError("registro operativo no encontrado")
        return entry

    def complete_task(self, entry_id: str) -> OperationalEntry:
        entry = self.get(entry_id)
        if entry.kind != "task": raise ContractError("solo se pueden completar tareas")
        if entry.status != "open": raise ContractError("la tarea ya no está abierta")
        return self._repository.update(replace(entry, status="completed", updated_at=_utc(self._clock.now())))

    def cancel(self, entry_id: str) -> OperationalEntry:
        entry = self.get(entry_id)
        if entry.status == "cancelled": raise ContractError("el registro ya está cancelado")
        return self._repository.update(replace(entry, status="cancelled", updated_at=_utc(self._clock.now())))

    def cancel_open_task(self, entry_id: str) -> OperationalEntry:
        """Cancela una tarea solo si todavía está abierta."""
        entry = self.get(entry_id)
        if entry.kind != "task":
            raise ContractError("solo se pueden cancelar tareas con esta operación")
        if entry.status != "open":
            raise ContractError("solo se pueden cancelar tareas abiertas")
        return self._repository.update(
            replace(entry, status="cancelled", updated_at=_utc(self._clock.now()))
        )

    def cancel_task(self, entry_id: str) -> OperationalEntry:
        entry = self.get(entry_id)
        if entry.kind != "task": raise ContractError("solo se pueden cancelar tareas con esta operación")
        return self.cancel(entry_id)

    def cancel_event(self, entry_id: str) -> OperationalEntry:
        entry = self.get(entry_id)
        if entry.kind != "event": raise ContractError("solo se pueden cancelar eventos con esta operación")
        return self.cancel(entry_id)

    def reschedule_event(self, entry_id: str, starts_at: datetime, *, ends_at: datetime | None = None) -> OperationalEntry:
        entry = self.get(entry_id)
        if entry.kind != "event": raise ContractError("solo se pueden reprogramar eventos")
        if entry.status != "open": raise ContractError("solo se pueden reprogramar eventos abiertos")
        return self._repository.update(replace(entry, starts_at=_utc(starts_at),
            ends_at=None if ends_at is None else _utc(ends_at), updated_at=_utc(self._clock.now())))
