"""Casos de uso mínimos para recuerdos personales explícitos."""

from typing import Protocol
from uuid import uuid4

from atlas.core.errors import ContractError
from atlas.personal_memory.models import PersonalMemoryEntry
from atlas.ports.clock import Clock


class PersonalMemoryRepository(Protocol):
    """Contrato estructural del repositorio de recuerdos personales."""

    def create(self, entry: PersonalMemoryEntry) -> PersonalMemoryEntry: ...
    def list(
        self, *, query: str | None = None, limit: int = 50
    ) -> tuple[PersonalMemoryEntry, ...]: ...
    def delete(self, memory_id: str) -> None: ...


class PersonalMemoryManager:
    """Coordina guardar, consultar y olvidar recuerdos solicitados por el usuario."""

    def __init__(self, repository: PersonalMemoryRepository, clock: Clock) -> None:
        required = ("create", "list", "delete")
        if any(not callable(getattr(repository, name, None)) for name in required):
            raise ContractError("repository no implementa PersonalMemoryRepository")
        if not callable(getattr(clock, "now", None)):
            raise ContractError("clock debe implementar now()")
        self._repository = repository
        self._clock = clock

    def remember(self, content: str) -> PersonalMemoryEntry:
        if not isinstance(content, str) or not content.strip():
            raise ContractError("el recuerdo no puede estar vacío")
        entry = PersonalMemoryEntry(
            memory_id=str(uuid4()),
            content=content.strip(),
            created_at=self._clock.now(),
        )
        return self._repository.create(entry)

    def list(
        self, *, query: str | None = None, limit: int = 50
    ) -> tuple[PersonalMemoryEntry, ...]:
        return self._repository.list(query=query, limit=limit)

    def forget(self, memory_id: str) -> None:
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ContractError("memory_id debe ser una cadena no vacía")
        self._repository.delete(memory_id.strip())
