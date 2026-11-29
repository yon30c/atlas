"""Puente conversacional para propuestas seguras de tareas y eventos."""
from datetime import datetime
import sqlite3

from atlas.application.operational_memory_manager import OperationalMemoryManager
from atlas.core.errors import AtlasError, ContractError
from atlas.personal_memory.operational_intents import OperationalIntent


class ConsoleOperationalAssistant:
    """Interpreta, consulta y solicita confirmación antes de mutar SQLite."""

    _OPERATIONAL_HINTS = (
        "tarea", "tareas", "pendiente", "pendientes", "recuérdame", "recuerdame",
        "recordatorio", "recordatorios", "agenda", "evento", "eventos", "cita",
        "citas", "agend", "program", "anota", "apunta", "recuerda", "recordar",
        "tengo que", "qué tengo", "que tengo", "próximos", "proximos", "vence", "vencen", "vencimiento", "vencimientos",
        "mis tareas", "my task", "my tasks", "schedule", "remind me",
        "completa", "completar", "completada", "completado", "termina la tarea", "finaliza la tarea", "cancela", "cancelar", "anula", "anular", "ya no necesito",
        "reprograma", "reprogramar", "posponer", "mover la cita", "cambiar la hora", "cambiar fecha",
    )

    def __init__(self, manager: OperationalMemoryManager, interpreter, date_resolver=None) -> None:
        if any(not callable(getattr(manager, name, None)) for name in (
            "create_task", "create_event", "list", "list_upcoming_events", "complete_task", "cancel_open_task", "reschedule_event",
        )):
            raise ContractError("manager operativo inválido")
        if not callable(getattr(interpreter, "interpret", None)):
            raise ContractError("interpreter debe implementar interpret(text)")
        if date_resolver is not None and any(not callable(getattr(date_resolver, name, None)) for name in ("resolve", "resolve_due_date", "resolve_date_range")):
            raise ContractError("date_resolver debe implementar resolve(expression), resolve_due_date(expression) y resolve_date_range(expression)")
        self._manager = manager
        self._interpreter = interpreter
        self._date_resolver = date_resolver
        self._pending: OperationalIntent | None = None
        self._pending_event_start: datetime | None = None
        self._pending_task_due: datetime | None = None
        self._pending_task_id: str | None = None
        self._pending_event_id: str | None = None

    @staticmethod
    def _format(item) -> str:
        when = item.due_at or item.starts_at
        when_label = "Vencimiento" if item.due_at is not None else "Inicio"
        when_text = "" if when is None else f" | {when_label}: {when.isoformat()}"
        location = "" if not item.location else f" | {item.location}"
        return f"{item.title}{when_text}{location} | ID: {item.entry_id}"

    def _confirm_pending(self, content: str) -> str:
        answer = content.strip().casefold()
        if answer in {"sí", "si", "sí.", "si.", "confirmar", "confirmo", "dale", "ok"}:
            intent = self._pending
            event_start = self._pending_event_start
            task_due = self._pending_task_due
            task_id = self._pending_task_id
            event_id = self._pending_event_id
            self._pending = None
            self._pending_event_start = None
            self._pending_task_due = None
            self._pending_task_id = None
            self._pending_event_id = None
            try:
                if intent.action == "create_task":
                    item = self._manager.create_task(intent.title, due_at=task_due)
                    return f"Tarea creada: {self._format(item)}"
                if intent.action == "create_event" and event_start is not None:
                    item = self._manager.create_event(
                        intent.title, event_start, location=intent.location,
                    )
                    return f"Evento creado: {self._format(item)}"
                if intent.action == "complete_task" and task_id is not None:
                    item = self._manager.complete_task(task_id)
                    return f"Tarea completada: {self._format(item)}"
                if intent.action == "cancel_task" and task_id is not None:
                    item = self._manager.cancel_open_task(task_id)
                    return f"Tarea cancelada: {self._format(item)}"
                if intent.action == "reschedule_event" and event_id is not None and event_start is not None:
                    item = self._manager.reschedule_event(event_id, event_start)
                    return f"Evento reprogramado: {self._format(item)}"
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No se pudo guardar la propuesta: {exc}"
            return "La propuesta ya no está disponible."
        if answer in {"no", "no.", "cancelar", "cancela"}:
            self._pending = None
            self._pending_event_start = None
            self._pending_task_due = None
            self._pending_task_id = None
            self._pending_event_id = None
            return "De acuerdo. No se realizó ningún cambio."
        return "Hay una propuesta pendiente. Responde «sí» para confirmarla o «no» para descartarla."

    def handle(self, content: str) -> str | None:
        if not isinstance(content, str) or not content.strip():
            return None
        if self._pending is not None:
            return self._confirm_pending(content)
        if content.lstrip().startswith("/"):
            return None
        normalized = content.casefold()
        if not any(hint in normalized for hint in self._OPERATIONAL_HINTS):
            return None
        try:
            intent = self._interpreter.interpret(content)
        except (AtlasError, ValueError) as exc:
            return f"No pude interpretar la solicitud: {exc}"
        if not isinstance(intent, OperationalIntent):
            return "El intérprete devolvió una propuesta inválida. No se realizó ningún cambio."
        if intent.action == "none":
            return None
        if intent.action == "clarification":
            return intent.clarification
        if intent.action in {"complete_task", "cancel_task"}:
            operation = "Completar" if intent.action == "complete_task" else "Cancelar"
            try:
                items = self._manager.list(kind="task", status="open")
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude localizar la tarea: {exc}"
            if len(items) >= 50:
                return (
                    "Hay demasiadas tareas abiertas para identificar una coincidencia con seguridad. "
                    "Usa /tasks y luego el comando explícito correspondiente con el ID."
                )
            matches = tuple(
                item for item in items
                if item.title.strip().casefold() == intent.title.strip().casefold()
            )
            if not matches:
                return (
                    f"No encontré una tarea abierta cuyo título sea exactamente «{intent.title}». "
                    "Consulta /tasks para revisar los títulos disponibles."
                )
            if len(matches) > 1:
                return (
                    f"Hay varias tareas abiertas llamadas «{intent.title}». "
                    "Consulta /tasks y usa el comando explícito con el ID para elegir una sin ambigüedad."
                )
            task = matches[0]
            self._pending = intent
            self._pending_event_start = None
            self._pending_task_due = None
            self._pending_task_id = task.entry_id
            self._pending_event_id = None
            return (
                f"{operation} tarea: {self._format(task)}\n"
                "¿Confirmas? Responde «sí» o «no»."
            )
        if intent.action == "reschedule_event":
            try:
                items = self._manager.list(kind="event", status="open")
                items = tuple(item for item in items if item.kind == "event" and item.status == "open")
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude localizar el evento: {exc}"
            if len(items) >= 50:
                return "Hay demasiados eventos abiertos para identificar una coincidencia con seguridad. Usa /events y luego /event move con el ID."
            matches = tuple(item for item in items if item.title.strip().casefold() == intent.title.strip().casefold())
            if not matches:
                return f"No encontré un evento abierto cuyo título sea exactamente «{intent.title}». Consulta /events para revisar los eventos disponibles."
            if len(matches) > 1:
                return f"Hay varios eventos abiertos llamados «{intent.title}». Consulta /events y usa /event move con el ID para elegir uno sin ambigüedad."
            event = matches[0]
            try:
                if intent.starts_at:
                    event_start = datetime.fromisoformat(intent.starts_at)
                else:
                    if self._date_resolver is None:
                        return "Para interpretar fechas como «mañana» configura ATLAS_TIMEZONE con una zona IANA, por ejemplo America/Santo_Domingo."
                    event_start = self._date_resolver.resolve(intent.time_expression)
            except (AtlasError, ValueError) as exc:
                return f"No pude resolver la nueva fecha del evento: {exc}"
            self._pending = intent
            self._pending_event_start = event_start
            self._pending_task_due = None
            self._pending_task_id = None
            self._pending_event_id = event.entry_id
            timezone_label = f" [{self._date_resolver.timezone_name}]" if intent.time_expression and self._date_resolver is not None else ""
            current_start = event.starts_at.astimezone(event_start.tzinfo)
            return (
                f"Reprogramar evento: {event.title} | Actual: {current_start.isoformat()} "
                f"| Nuevo inicio: {event_start.isoformat()}{timezone_label} | ID: {event.entry_id}\n"
                "¿Confirmas? Responde «sí» o «no»."
            )
        if intent.action == "list_tasks":
            try:
                if intent.date_expression:
                    if self._date_resolver is None:
                        return "Para consultar fechas relativas configura ATLAS_TIMEZONE con una zona IANA, por ejemplo America/Santo_Domingo."
                    start, end = self._date_resolver.resolve_date_range(intent.date_expression)
                    items = self._manager.list(kind="task", status="open", from_at=start, until_at=end)
                else:
                    items = self._manager.list(kind="task", status="open")
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude consultar las tareas: {exc}"
            heading = "Tareas con vencimiento en el periodo consultado:\n" if intent.date_expression else "Tareas pendientes:\n"
            empty = "No tienes tareas con vencimiento en el periodo consultado." if intent.date_expression else "No tienes tareas pendientes."
            return heading + (
                "\n".join(f"- {self._format(item)}" for item in items)
                if items else empty
            )
        if intent.action == "list_events":
            try:
                if intent.date_expression:
                    if self._date_resolver is None:
                        return "Para consultar fechas relativas configura ATLAS_TIMEZONE con una zona IANA, por ejemplo America/Santo_Domingo."
                    start, end = self._date_resolver.resolve_date_range(intent.date_expression)
                    items = self._manager.list(kind="event", status="open", from_at=start, until_at=end)
                else:
                    items = self._manager.list_upcoming_events()
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude consultar los eventos: {exc}"
            heading = "Eventos para el periodo consultado:\n" if intent.date_expression else "Próximos eventos:\n"
            return heading + (
                "\n".join(f"- {self._format(item)}" for item in items)
                if items else (
                    "No tienes eventos para el periodo consultado."
                    if intent.date_expression else "No tienes próximos eventos."
                )
            )
        if intent.action == "create_task":
            task_due = None
            if intent.due_at:
                try:
                    task_due = datetime.fromisoformat(intent.due_at)
                except ValueError as exc:
                    return f"No pude resolver el vencimiento de la tarea: {exc}"
            elif intent.time_expression:
                if self._date_resolver is None:
                    return (
                        "Para interpretar vencimientos como «mañana» configura ATLAS_TIMEZONE "
                        "con una zona IANA, por ejemplo America/Santo_Domingo."
                    )
                try:
                    task_due = self._date_resolver.resolve_due_date(intent.time_expression)
                except (AtlasError, ValueError) as exc:
                    return f"No pude resolver el vencimiento de la tarea: {exc}"
            self._pending = intent
            self._pending_event_start = None
            self._pending_task_due = task_due
            self._pending_task_id = None
            self._pending_event_id = None
            preview = f"Crear tarea: {intent.title}"
            if task_due is not None:
                preview += f" | Vencimiento: {task_due.isoformat()}"
                if intent.time_expression and self._date_resolver is not None:
                    preview += f" [{self._date_resolver.timezone_name}]"
            return preview + "\n¿Confirmas? Responde «sí» o «no»."
        if intent.action == "create_event":
            try:
                if intent.starts_at:
                    event_start = datetime.fromisoformat(intent.starts_at)
                else:
                    if self._date_resolver is None:
                        return (
                            "Para interpretar fechas como «mañana» configura ATLAS_TIMEZONE "
                            "con una zona IANA, por ejemplo America/Santo_Domingo."
                        )
                    event_start = self._date_resolver.resolve(intent.time_expression)
            except (AtlasError, ValueError) as exc:
                return f"No pude resolver la fecha del evento: {exc}"
            self._pending = intent
            self._pending_event_start = event_start
            self._pending_task_due = None
            self._pending_task_id = None
            self._pending_event_id = None
            timezone_label = (
                f" [{self._date_resolver.timezone_name}]"
                if intent.time_expression and self._date_resolver is not None else ""
            )
            preview = f"Crear evento: {intent.title} | {event_start.isoformat()}{timezone_label}"
            if intent.location:
                preview += f" | {intent.location}"
            return preview + "\n¿Confirmas? Responde «sí» o «no»."
        return "Esa operación todavía no está disponible en lenguaje natural."
