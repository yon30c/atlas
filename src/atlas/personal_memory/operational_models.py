"""Modelos de tareas y eventos personales modificables."""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from atlas.core.errors import ContractError

def _aware(value: datetime | None, field: str, required: bool = False) -> None:
    if value is None:
        if required: raise ContractError(f"{field} es obligatorio")
    elif not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ContractError(f"{field} debe incluir zona horaria u offset")

def _text(value: str, field: str, maximum: int, required: bool = False) -> None:
    if not isinstance(value, str): raise ContractError(f"{field} debe ser texto")
    if required and not value.strip(): raise ContractError(f"{field} no puede estar vacío")
    if len(value) > maximum: raise ContractError(f"{field} no puede superar {maximum} caracteres")

@dataclass(frozen=True, slots=True)
class OperationalEntry:
    entry_id: str
    kind: str
    title: str
    description: str
    status: str
    starts_at: datetime | None
    ends_at: datetime | None
    due_at: datetime | None
    location: str
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        try: UUID(self.entry_id)
        except (ValueError, TypeError, AttributeError) as exc: raise ContractError("entry_id debe ser UUID") from exc
        if self.kind not in {"task", "event"}: raise ContractError("kind debe ser task o event")
        if self.status not in {"open", "completed", "cancelled"}: raise ContractError("status no válido")
        _text(self.title, "title", 200, True)
        _text(self.description, "description", 2000)
        _text(self.location, "location", 300)
        _aware(self.created_at, "created_at", True)
        _aware(self.updated_at, "updated_at", True)
        _aware(self.starts_at, "starts_at", self.kind == "event")
        _aware(self.ends_at, "ends_at")
        _aware(self.due_at, "due_at")
        if self.kind == "task" and (self.starts_at is not None or self.ends_at is not None or self.location):
            raise ContractError("una tarea no puede tener inicio, fin ni ubicación")
        if self.kind == "event" and self.due_at is not None:
            raise ContractError("un evento no puede tener due_at")
        if self.ends_at is not None and self.starts_at is not None:
            if self.ends_at.timestamp() < self.starts_at.timestamp():
                raise ContractError("ends_at no puede ser anterior a starts_at")
