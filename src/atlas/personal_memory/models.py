"""Modelo mínimo de recuerdos personales explícitos."""

from dataclasses import dataclass
from datetime import datetime, timezone

from atlas.core.errors import ContractError


MAX_MEMORY_CONTENT_CHARS = 4000


@dataclass(frozen=True, slots=True)
class PersonalMemoryEntry:
    """Un recuerdo textual guardado explícitamente por el propietario."""

    memory_id: str
    content: str
    created_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.memory_id, str) or not self.memory_id.strip():
            raise ContractError("memory_id debe ser una cadena no vacía")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ContractError("content debe ser una cadena no vacía")
        if len(self.content) > MAX_MEMORY_CONTENT_CHARS:
            raise ContractError(
                f"content no puede superar {MAX_MEMORY_CONTENT_CHARS} caracteres"
            )
        if not isinstance(self.created_at, datetime):
            raise ContractError("created_at debe ser datetime")
        if (
            self.created_at.tzinfo is None
            or self.created_at.utcoffset() != timezone.utc.utcoffset(self.created_at)
        ):
            raise ContractError("created_at debe estar en UTC")
