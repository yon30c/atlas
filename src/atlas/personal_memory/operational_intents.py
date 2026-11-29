"""Contrato cerrado para intenciones naturales de tareas y eventos."""
from dataclasses import dataclass
from datetime import datetime
import json

from atlas.core.errors import ContractError


_ALLOWED_ACTIONS = {"none", "clarification", "create_task", "create_event", "list_tasks", "list_events", "complete_task", "cancel_task", "reschedule_event"}
_FIELDS = {"action", "title", "starts_at", "time_expression", "due_at", "location", "clarification", "date_expression"}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("clave JSON duplicada")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class OperationalIntent:
    """Propuesta de intención; nunca representa autorización ni ejecución."""

    action: str
    title: str = ""
    starts_at: str = ""
    time_expression: str = ""
    due_at: str = ""
    location: str = ""
    clarification: str = ""
    date_expression: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.action, str) or self.action not in _ALLOWED_ACTIONS:
            raise ContractError("acción operativa no permitida")
        for name in ("title", "starts_at", "time_expression", "due_at", "location", "clarification", "date_expression"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise ContractError(f"{name} debe ser texto")
        if self.action in {"complete_task", "cancel_task"}:
            if not self.title.strip():
                raise ContractError(f"{self.action} requiere el título literal de la tarea")
            if self.starts_at or self.time_expression or self.due_at or self.location or self.clarification or self.date_expression:
                raise ContractError(f"{self.action} contiene campos no aplicables")
        if self.action == "reschedule_event":
            if not self.title.strip() or bool(self.starts_at) == bool(self.time_expression):
                raise ContractError("reprogramar un evento requiere título y exactamente una nueva fecha explícita o expresión relativa")
            if self.due_at or self.location or self.clarification or self.date_expression:
                raise ContractError("la reprogramación contiene campos no aplicables")
            if self.starts_at:
                try:
                    parsed = datetime.fromisoformat(self.starts_at)
                except ValueError as exc:
                    raise ContractError("nuevo inicio de evento inválido") from exc
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ContractError("el nuevo inicio debe incluir zona u offset explícito")
        if self.action == "create_task":
            if not self.title.strip():
                raise ContractError("la tarea requiere título")
            if self.starts_at or self.location or self.clarification or self.date_expression or (self.due_at and self.time_expression):
                raise ContractError("la tarea contiene campos no aplicables o dos vencimientos")
            if self.due_at:
                try:
                    parsed = datetime.fromisoformat(self.due_at)
                except ValueError as exc:
                    raise ContractError("vencimiento de tarea inválido") from exc
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ContractError("el vencimiento debe incluir zona u offset explícito")
        if self.action == "create_event":
            if not self.title.strip() or bool(self.starts_at) == bool(self.time_expression):
                raise ContractError("el evento requiere título y exactamente una fecha explícita o expresión relativa")
            if self.clarification or self.due_at or self.date_expression:
                raise ContractError("el evento contiene campos no aplicables")
            if self.starts_at:
                try:
                    parsed = datetime.fromisoformat(self.starts_at)
                except ValueError as exc:
                    raise ContractError("inicio de evento inválido") from exc
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ContractError("el inicio debe incluir zona u offset explícito")
        if self.action == "clarification":
            if not self.clarification.strip():
                raise ContractError("la aclaración no puede estar vacía")
            if self.title or self.starts_at or self.time_expression or self.due_at or self.location or self.date_expression:
                raise ContractError("la aclaración contiene campos no aplicables")
        if self.action in {"list_tasks", "list_events"} and any(
            getattr(self, field) for field in ("title", "starts_at", "time_expression", "due_at", "location", "clarification")
        ):
            raise ContractError("la consulta contiene campos no aplicables")
        if self.action == "none" and any(
            getattr(self, field) for field in ("title", "starts_at", "time_expression", "due_at", "location", "clarification", "date_expression")
        ):
            raise ContractError("la intención contiene campos no aplicables")

    @classmethod
    def from_json(cls, content: str, *, user_text: str) -> "OperationalIntent":
        """Valida JSON exacto y evita fechas/expresiones inventadas por el modelo."""
        if not isinstance(content, str) or not isinstance(user_text, str):
            raise ContractError("la salida y el texto original deben ser cadenas")
        try:
            payload = json.loads(content, object_pairs_hook=_unique_object)
        except (json.JSONDecodeError, ValueError) as exc:
            raise ContractError("el modelo no devolvió JSON válido y sin claves duplicadas") from exc
        if not isinstance(payload, dict) or set(payload) != _FIELDS:
            raise ContractError("la intención debe usar exactamente los campos permitidos")
        intent = cls(**payload)
        if intent.action in {"list_tasks", "list_events"}:
            if intent.date_expression and intent.date_expression.casefold() not in user_text.casefold():
                raise ContractError("la expresión de consulta debe aparecer literalmente en el mensaje del usuario")
        if intent.action in {"complete_task", "cancel_task"}:
            if intent.title.casefold() not in user_text.casefold():
                raise ContractError("el título de la tarea debe aparecer literalmente en el mensaje del usuario")
        if intent.action == "reschedule_event":
            if intent.title.casefold() not in user_text.casefold():
                raise ContractError("el título del evento debe aparecer literalmente en el mensaje del usuario")
            if intent.starts_at and intent.starts_at not in user_text:
                raise ContractError("la nueva fecha ISO debe aparecer literalmente en el mensaje del usuario")
            if intent.time_expression and intent.time_expression.casefold() not in user_text.casefold():
                raise ContractError("la nueva expresión relativa debe aparecer literalmente en el mensaje del usuario")
        if intent.action == "create_task":
            if intent.due_at and intent.due_at not in user_text:
                raise ContractError("el vencimiento ISO debe aparecer literalmente en el mensaje del usuario")
            if intent.time_expression and intent.time_expression.casefold() not in user_text.casefold():
                raise ContractError("la expresión de vencimiento debe aparecer literalmente en el mensaje del usuario")
        if intent.action == "create_event":
            if intent.starts_at and intent.starts_at not in user_text:
                raise ContractError("la fecha ISO debe aparecer literalmente en el mensaje del usuario")
            if intent.time_expression and intent.time_expression.casefold() not in user_text.casefold():
                raise ContractError("la expresión relativa debe aparecer literalmente en el mensaje del usuario")
            if intent.location and intent.location not in user_text:
                raise ContractError("la ubicación debe aparecer literalmente en el mensaje del usuario")
        return intent
