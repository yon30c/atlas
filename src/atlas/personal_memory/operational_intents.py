"""Contrato cerrado para intenciones naturales de tareas y eventos."""
from dataclasses import dataclass
from datetime import datetime
import json

from atlas.core.errors import ContractError


_ALLOWED_ACTIONS = {"none", "clarification", "create_task", "create_event", "list_tasks", "list_events"}
_FIELDS = {"action", "title", "starts_at", "location", "clarification"}


@dataclass(frozen=True, slots=True)
class OperationalIntent:
    """Propuesta de intención; nunca representa autorización ni ejecución."""

    action: str
    title: str = ""
    starts_at: str = ""
    location: str = ""
    clarification: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.action, str) or self.action not in _ALLOWED_ACTIONS:
            raise ContractError("acción operativa no permitida")
        for name in ("title", "starts_at", "location", "clarification"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise ContractError(f"{name} debe ser texto")
        if self.action == "create_task" and not self.title.strip():
            raise ContractError("la tarea requiere título")
        if self.action == "create_event":
            if not self.title.strip() or not self.starts_at.strip():
                raise ContractError("el evento requiere título e inicio")
            try:
                parsed = datetime.fromisoformat(self.starts_at)
            except ValueError as exc:
                raise ContractError("inicio de evento inválido") from exc
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ContractError("el inicio debe incluir zona u offset explícito")
        if self.action == "clarification" and not self.clarification.strip():
            raise ContractError("la aclaración no puede estar vacía")
        if self.action in {"none", "list_tasks", "list_events"} and any(
            getattr(self, field) for field in ("title", "starts_at", "location", "clarification")
        ):
            raise ContractError("la intención contiene campos no aplicables")

    @classmethod
    def from_json(cls, content: str, *, user_text: str) -> "OperationalIntent":
        """Valida JSON exacto y evita fechas inventadas por el modelo."""
        if not isinstance(content, str) or not isinstance(user_text, str):
            raise ContractError("la salida y el texto original deben ser cadenas")
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ContractError("el modelo no devolvió JSON válido") from exc
        if not isinstance(payload, dict) or set(payload) != _FIELDS:
            raise ContractError("la intención debe usar exactamente los campos permitidos")
        intent = cls(**payload)
        if intent.action == "create_event" and intent.starts_at not in user_text:
            raise ContractError("la fecha debe aparecer literalmente en el mensaje del usuario")
        return intent
