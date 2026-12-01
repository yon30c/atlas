"""Puente conversacional para propuestas seguras de tareas y eventos."""
from datetime import datetime, time, timedelta, timezone
import logging
import re
import sqlite3
from zoneinfo import ZoneInfo

from atlas.application.operational_memory_manager import OperationalMemoryManager
from atlas.assistant.models import ConversationMessageRole
from atlas.core.errors import AtlasError, ContractError
from atlas.personal_memory.operational_intents import OperationalIntent


_logger = logging.getLogger(__name__)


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
        "semana",
    )
    _WEEK_EXPRESSION = re.compile(
        r"(?P<period>esta\s+semana|(?:la\s+)?pr[oó]xima\s+semana|la\s+semana\s+que\s+viene|la\s+semana\s+siguiente)",
        re.IGNORECASE,
    )
    _WEEK_FOLLOW_UP = re.compile(
        r"^\s*[¿¡]?\s*y\s+(?:para\s+)?"
        r"(?P<period>esta\s+semana|(?:la\s+)?pr[oó]xima\s+semana|la\s+semana\s+que\s+viene|la\s+semana\s+siguiente)"
        r"\s*[?!.]*\s*$",
        re.IGNORECASE,
    )
    _WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
    _DAY_FOLLOW_UP = re.compile(
        r"^\s*[¿¡]?\s*(?:y\s+)?(?:para\s+)?(?:el\s+)?"
        r"(?P<weekday>lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)"
        r"\s*[?!.]*\s*$",
        re.IGNORECASE,
    )
    _KIND_FOLLOW_UP = re.compile(
        r"^\s*[¿¡]?\s*y\s+(?:(?:los|las|el|la)\s+)?"
        r"(?P<kind>eventos?|citas?|tareas?|pendientes?)\s*[?!.]*\s*$",
        re.IGNORECASE,
    )
    _MONTHS = (
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    )

    def __init__(
        self, manager: OperationalMemoryManager, interpreter, date_resolver=None,
        response_formatter=None, conversation_history_store=None, conversation_id=None,
        retrieval_planner=None, retrieval_coordinator=None,
    ) -> None:
        if any(not callable(getattr(manager, name, None)) for name in (
            "create_task", "create_event", "list", "list_upcoming_events", "complete_task", "cancel_open_task", "reschedule_event",
        )):
            raise ContractError("manager operativo inválido")
        if not callable(getattr(interpreter, "interpret", None)):
            raise ContractError("interpreter debe implementar interpret(text)")
        if date_resolver is not None and any(not callable(getattr(date_resolver, name, None)) for name in ("resolve", "resolve_due_date", "resolve_date_range")):
            raise ContractError("date_resolver debe implementar resolve(expression), resolve_due_date(expression) y resolve_date_range(expression)")
        if response_formatter is not None and any(
            not callable(getattr(response_formatter, name, None))
            for name in ("format_events", "format_tasks")
        ):
            raise ContractError("response_formatter debe implementar format_events() y format_tasks()")
        if conversation_history_store is not None and any(
            not callable(getattr(conversation_history_store, name, None))
            for name in ("get_history", "append_turn")
        ):
            raise ContractError("conversation_history_store debe implementar get_history() y append_turn()")
        if conversation_id is not None and (
            not isinstance(conversation_id, str) or not conversation_id.strip()
        ):
            raise ContractError("conversation_id debe ser texto no vacío")
        if conversation_history_store is not None and conversation_id is None:
            raise ContractError("conversation_id es obligatorio con conversation_history_store")
        if (retrieval_planner is None) != (retrieval_coordinator is None):
            raise ContractError("retrieval_planner y retrieval_coordinator deben configurarse juntos")
        if retrieval_planner is not None and not callable(getattr(retrieval_planner, "plan", None)):
            raise ContractError("retrieval_planner debe implementar plan(message, ...)")
        if retrieval_coordinator is not None and not callable(getattr(retrieval_coordinator, "execute", None)):
            raise ContractError("retrieval_coordinator debe implementar execute(plan)")
        self._manager = manager
        self._interpreter = interpreter
        self._date_resolver = date_resolver
        self._response_formatter = response_formatter
        self._conversation_history_store = conversation_history_store
        self._conversation_id = conversation_id
        self._retrieval_planner = retrieval_planner
        self._retrieval_coordinator = retrieval_coordinator
        self._history_for_current_turn = ()
        self._pending: OperationalIntent | None = None
        self._pending_event_start: datetime | None = None
        self._pending_task_due: datetime | None = None
        self._pending_task_id: str | None = None
        self._pending_event_id: str | None = None
        self._last_query_kind: str | None = None
        self._last_query_week_expression: str | None = None
        self._last_query_date_expression: str | None = None

    @staticmethod
    def _format(item) -> str:
        when = item.due_at or item.starts_at
        when_label = "Vencimiento" if item.due_at is not None else "Inicio"
        when_text = "" if when is None else f" | {when_label}: {when.isoformat()}"
        location = "" if not item.location else f" | {item.location}"
        return f"{item.title}{when_text}{location} | ID: {item.entry_id}"

    @classmethod
    def _explicit_week_query(cls, content: str) -> OperationalIntent | None:
        period_match = cls._WEEK_EXPRESSION.search(content)
        if period_match is None:
            return None
        normalized = content.casefold()
        if "?" not in content and not re.search(
            r"\b(?:qué|que|cuáles|cuales|hay|muéstrame|muestrame|muestra|dime|lista|listar|"
            r"consultar|consulta|ver)\b",
            normalized,
        ):
            return None
        if re.search(
            r"\b(?:crea|crear|agendar|agendo|programa|programar|añade|agrega|anota|apunta|"
            r"reprograma|reprogramar|cancela|cancelar|elimina|eliminar|borra|borrar)\b",
            normalized,
        ):
            return None
        if re.search(r"\b(?:eventos?|citas?)\b", normalized):
            return OperationalIntent("list_events", date_expression=period_match.group("period"))
        if re.search(r"\b(?:tareas?|pendientes?)\b", normalized):
            return OperationalIntent("list_tasks", date_expression=period_match.group("period"))
        return None

    def _follow_up_week_query(self, content: str) -> OperationalIntent | None:
        match = self._WEEK_FOLLOW_UP.fullmatch(content)
        if match is None:
            return None
        query_context = self._query_context()
        query_kind = query_context[0] if query_context is not None else self._last_query_kind
        if query_kind not in {"list_events", "list_tasks"}:
            return None
        return OperationalIntent(query_kind, date_expression=match.group("period"))

    @classmethod
    def _follow_up_kind(cls, content: str) -> str | None:
        match = cls._KIND_FOLLOW_UP.fullmatch(content)
        if match is None:
            return None
        value = match.group("kind").casefold()
        return "list_tasks" if value.startswith(("tarea", "pendiente")) else "list_events"

    def _query_context(self):
        if (
            self._last_query_kind in {"list_events", "list_tasks"}
            and self._last_query_week_expression
        ):
            return (
                self._last_query_kind,
                self._last_query_week_expression,
                self._last_query_date_expression,
            )
        requested_kind = None
        weekday_expression = None
        for message in reversed(self._history_for_current_turn):
            if message.role is not ConversationMessageRole.USER:
                continue
            kind = self._follow_up_kind(message.content)
            if kind is not None:
                requested_kind = kind
                continue
            day_match = self._DAY_FOLLOW_UP.fullmatch(message.content)
            if day_match is not None:
                weekday_expression = day_match.group("weekday")
                continue
            week_intent = self._explicit_week_query(message.content)
            if week_intent is not None:
                return (
                    requested_kind or week_intent.action,
                    week_intent.date_expression,
                    weekday_expression,
                )
            break
        return None

    def _weekday_range(self, week_expression: str, weekday_expression: str):
        if self._date_resolver is None:
            raise ContractError(
                "Para consultar fechas relativas configura ATLAS_TIMEZONE con una zona IANA, "
                "por ejemplo America/Santo_Domingo."
            )
        week_start, _ = self._date_resolver.resolve_date_range(week_expression)
        weekday = weekday_expression.casefold().replace("é", "e").replace("á", "a")
        weekday_names = tuple(
            value.replace("é", "e").replace("á", "a") for value in self._WEEKDAYS
        )
        target_date = week_start.date() + timedelta(days=weekday_names.index(weekday))
        start = datetime.combine(target_date, time.min, tzinfo=week_start.tzinfo)
        end = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=week_start.tzinfo)
        return start, end

    def _event_when(self, item) -> str:
        value = item.starts_at
        timezone_label = " UTC"
        if self._date_resolver is not None:
            value = value.astimezone(ZoneInfo(self._date_resolver.timezone_name))
            timezone_label = ""
        else:
            value = value.astimezone(timezone.utc)
        hour = value.hour % 12 or 12
        meridiem = "a. m." if value.hour < 12 else "p. m."
        return (
            f"el {self._WEEKDAYS[value.weekday()]} {value.day} de "
            f"{self._MONTHS[value.month - 1]} de {value.year} "
            f"a las {hour}:{value.minute:02d} {meridiem}{timezone_label}"
        )

    @staticmethod
    def _period_label(expression: str) -> str:
        normalized = expression.casefold()
        if normalized == "esta semana":
            return "esta semana"
        if "semana" in normalized:
            return "la próxima semana"
        return expression

    def _format_event_query(self, items, date_expression: str, question: str) -> str:
        period = self._period_label(date_expression) if date_expression else ""
        if self._response_formatter is not None:
            events = tuple(
                {
                    "title": item.title,
                    "when": self._event_when(item),
                    "location": item.location or "",
                }
                for item in items
            )
            timezone_name = (
                self._date_resolver.timezone_name
                if self._date_resolver is not None else "UTC"
            )
            try:
                formatted = self._response_formatter.format_events(
                    question=question,
                    period=period,
                    timezone_name=timezone_name,
                    events=events,
                    history=self._history_for_current_turn,
                )
            except (AtlasError, TypeError, ValueError):
                formatted = None
            if isinstance(formatted, str) and formatted.strip():
                return formatted.strip()
        if not items:
            return (
                f"No tienes eventos programados para {period}."
                if period else "No tienes próximos eventos."
            )
        if len(items) == 1:
            item = items[0]
            prefix = (
                f"Para {period}, tu evento «{item.title}» está programado para "
                if period else f"Tu próximo evento es «{item.title}», programado para "
            )
            sentence = prefix + self._event_when(item)
            if item.location:
                sentence += f" en {item.location}"
            return sentence if sentence.endswith(".") else sentence + "."
        heading = (
            f"Para {period}, tienes {len(items)} eventos programados:"
            if period else "Estos son tus próximos eventos:"
        )
        return heading + "\n" + "\n".join(
            f"- «{item.title}», {self._event_when(item)}"
            + (f" en {item.location}" if item.location else "")
            for item in items
        )

    def _task_due_when(self, item) -> str:
        value = item.due_at
        if self._date_resolver is not None:
            value = value.astimezone(ZoneInfo(self._date_resolver.timezone_name))
            timezone_label = ""
        else:
            value = value.astimezone(timezone.utc)
            timezone_label = " UTC"
        hour = value.hour % 12 or 12
        meridiem = "a. m." if value.hour < 12 else "p. m."
        return (
            f"el {self._WEEKDAYS[value.weekday()]} {value.day} de "
            f"{self._MONTHS[value.month - 1]} de {value.year} "
            f"a las {hour}:{value.minute:02d} {meridiem}{timezone_label}"
        )

    def _format_task_query(self, items, date_expression: str, question: str) -> str:
        period = self._period_label(date_expression) if date_expression else ""
        if self._response_formatter is not None:
            tasks = tuple(
                {
                    "title": item.title,
                    "when": (
                        f"vence {self._task_due_when(item)}"
                        if item.due_at is not None else "sin vencimiento"
                    ),
                    "location": "",
                }
                for item in items
            )
            timezone_name = (
                self._date_resolver.timezone_name
                if self._date_resolver is not None else "UTC"
            )
            try:
                formatted = self._response_formatter.format_tasks(
                    question=question,
                    period=period,
                    timezone_name=timezone_name,
                    tasks=tasks,
                    history=self._history_for_current_turn,
                )
            except (AtlasError, TypeError, ValueError):
                formatted = None
            if isinstance(formatted, str) and formatted.strip():
                return formatted.strip()
        if not items:
            return (
                f"No tienes tareas pendientes para {period}."
                if period else "No tienes tareas pendientes."
            )
        if len(items) == 1:
            item = items[0]
            due = (
                f", con vencimiento {self._task_due_when(item)}"
                if item.due_at is not None else ""
            )
            sentence = f"Tienes pendiente «{item.title}»{due}"
            return sentence if sentence.endswith(".") else sentence + "."
        heading = (
            f"Tienes {len(items)} tareas pendientes para {period}:"
            if period else f"Tienes {len(items)} tareas pendientes:"
        )
        return heading + "\n" + "\n".join(
            f"- «{item.title}»"
            + (
                f", vence {self._task_due_when(item)}"
                if item.due_at is not None else ""
            )
            for item in items
        )

    def _execute_retrieval_plan(self, content: str) -> str | None:
        """Planifica lecturas con Gemma y ejecuta únicamente capacidades registradas."""
        if self._retrieval_planner is None or self._retrieval_coordinator is None:
            return None
        normalized = content.casefold()
        write_hints = (
            "recuérdame", "recuerdame", "crear", "crea ", "crear ",
            "agendar", "anota", "apunta", "añade", "agrega",
            "completa", "completar", "marca la tarea", "marcar la tarea",
            "termina la tarea", "finaliza la tarea", "cancela", "cancelar",
            "anula", "reprograma", "reprogramar", "posponer",
            "mover la cita", "cambiar la hora", "cambiar fecha",
        )
        if any(hint in normalized for hint in write_hints) or re.match(
            r"^\s*(?:agenda|programa|programar)\s+", content, re.IGNORECASE,
        ):
            return None
        # Follow-ups that only change the record kind (for example, "¿y eventos?")
        # inherit the last explicit temporal scope deterministically in Atlas.
        # Do not ask Gemma to reconstruct this small, already-resolved transition.
        if (
            self._follow_up_kind(content) is not None
            or self._follow_up_week_query(content) is not None
        ) and self._query_context() is not None:
            return None
        candidate = (
            any(hint in normalized for hint in self._OPERATIONAL_HINTS)
            or self._DAY_FOLLOW_UP.fullmatch(content) is not None
            or self._follow_up_kind(content) is not None
            or self._follow_up_week_query(content) is not None
        )
        if not candidate:
            return None
        history = tuple(
            {"role": message.role.value, "content": message.content}
            for message in self._history_for_current_turn
        )
        available = getattr(self._retrieval_coordinator, "capability_ids", ("events.search", "tasks.search"))
        stage = "planner"
        try:
            plan = self._retrieval_planner.plan(
                content, history=history, available_capabilities=available,
            )
            if plan.outcome == "no_retrieval":
                return "No pude identificar una consulta de lectura autorizada. No se ejecutó ninguna operación."
            if plan.outcome == "clarify":
                return plan.clarification["question"]
            # A relative expression must be traceable to the current request
            # or a previous user turn. Gemma cannot invent a temporal filter.
            user_texts = [content.casefold()]
            user_texts.extend(
                message.content.casefold()
                for message in self._history_for_current_turn
                if message.role is ConversationMessageRole.USER
            )
            stage = "coordinator"
            execution = self._retrieval_coordinator.execute(
                plan, user_messages=user_texts,
            )
        except (AtlasError, ValueError, TypeError, sqlite3.Error) as exc:
            cause = exc.__cause__
            _logger.warning(
                "operational retrieval rejected stage=%s error_type=%s cause_type=%s",
                stage,
                type(exc).__name__,
                type(cause).__name__ if cause is not None else "none",
            )
            self._last_query_kind = None
            self._last_query_week_expression = None
            self._last_query_date_expression = None
            return "No pude validar o ejecutar la consulta. No se realizó ninguna modificación."
        self._last_query_kind = None
        self._last_query_week_expression = None
        self._last_query_date_expression = None
        self._remember_retrieval_week_scope(plan)
        return self._format_retrieval_execution(execution, plan, content)

    def _remember_retrieval_week_scope(self, plan) -> None:
        """Conserva el último alcance semanal validado por Atlas tras una lectura."""
        requests = tuple(plan.requests)
        if not requests:
            return
        expressions = []
        capabilities = []
        for request in requests:
            capabilities.append(request.capability)
            time_range = request.arguments.get("time_range")
            if not isinstance(time_range, dict):
                return
            if time_range.get("kind") != "relative_expression":
                return
            expression = time_range.get("text")
            if not isinstance(expression, str) or self._WEEK_EXPRESSION.fullmatch(expression) is None:
                return
            expressions.append(expression)
        if not expressions or len(set(expressions)) != 1:
            return
        supported = {"events.search", "tasks.search"}
        if any(capability not in supported for capability in capabilities):
            return
        self._last_query_kind = (
            "list_events" if "events.search" in capabilities else "list_tasks"
        )
        self._last_query_week_expression = expressions[0]
        self._last_query_date_expression = expressions[0]

    def _format_retrieval_execution(self, execution, plan, question: str) -> str:
        """Presenta resultados normalizados; no entrega objetos internos al modelo."""
        by_capability = {item.capability: item for item in execution.results}
        period = ""
        for request in plan.requests:
            time_range = request.arguments.get("time_range")
            if time_range is not None:
                period = time_range["text"]
                break
        timezone_name = (
            self._date_resolver.timezone_name
            if self._date_resolver is not None else "UTC"
        )
        timezone_info = ZoneInfo(timezone_name)

        def local_when(value: str) -> str:
            if not value:
                return "sin fecha"
            moment = datetime.fromisoformat(value).astimezone(timezone_info)
            weekdays = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
            months = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
                      "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
            hour = moment.hour % 12 or 12
            meridiem = "a. m." if moment.hour < 12 else "p. m."
            return (
                f"el {weekdays[moment.weekday()]} {moment.day} de "
                f"{months[moment.month - 1]} de {moment.year} "
                f"a las {hour}:{moment.minute:02d} {meridiem}"
            )

        event_result = by_capability.get("events.search")
        task_result = by_capability.get("tasks.search")
        if len(execution.results) == 1:
            result = execution.results[0]
            if result.capability == "events.search":
                records = tuple({
                    "title": item.title, "when": local_when(item.when),
                    "location": item.location,
                } for item in result.records)
                if self._response_formatter is not None and not result.truncated:
                    try:
                        formatted = self._response_formatter.format_events(
                            question=question, period=period, timezone_name=timezone_name,
                            events=records, history=self._history_for_current_turn,
                        )
                    except (AtlasError, TypeError, ValueError):
                        formatted = None
                    if isinstance(formatted, str) and formatted.strip():
                        return formatted.strip()
                if not records:
                    return f"No tienes eventos programados{f' para {period}' if period else ''}."
                lines = [
                    f"- {item['title']}: {item['when']}"
                    + (f" en {item['location']}" if item["location"] else "")
                    for item in records
                ]
                if result.truncated:
                    lines.append("- Hay más eventos; se muestran los primeros.")
                return "Estos son tus eventos:\\n" + "\\n".join(lines)
            records = tuple({
                "title": item.title,
                "when": f"vence {local_when(item.when)}" if item.when else "sin vencimiento",
                "location": "",
            } for item in result.records)
            if self._response_formatter is not None and not result.truncated:
                try:
                    formatted = self._response_formatter.format_tasks(
                        question=question, period=period, timezone_name=timezone_name,
                        tasks=records, history=self._history_for_current_turn,
                    )
                except (AtlasError, TypeError, ValueError):
                    formatted = None
                if isinstance(formatted, str) and formatted.strip():
                    return formatted.strip()
            if not records:
                return f"No tienes tareas pendientes{f' para {period}' if period else ''}."
            lines = [f"- {item['title']} ({item['when']})" for item in records]
            if result.truncated:
                lines.append("- Hay más tareas; se muestran las primeras.")
            return "Estas son tus tareas:\\n" + "\\n".join(lines)

        if (
            self._response_formatter is not None
            and callable(getattr(self._response_formatter, "format_combined", None))
            and event_result is not None and task_result is not None
            and not event_result.truncated and not task_result.truncated
        ):
            events = tuple({
                "title": item.title, "when": local_when(item.when),
                "location": item.location,
            } for item in event_result.records)
            tasks = tuple({
                "title": item.title,
                "when": f"vence {local_when(item.when)}" if item.when else "sin vencimiento",
                "location": "",
            } for item in task_result.records)
            try:
                formatted = self._response_formatter.format_combined(
                    question=question, period=period, timezone_name=timezone_name,
                    events=events, tasks=tasks, history=self._history_for_current_turn,
                )
            except (AtlasError, TypeError, ValueError):
                formatted = None
            if isinstance(formatted, str) and formatted.strip():
                return formatted.strip()

        heading = f"Para {period}, esto es lo que tienes:" if period else "Esto es lo que tienes:"
        sections = [heading]
        for label, result in (("Eventos", event_result), ("Tareas", task_result)):
            if result is None:
                continue
            if not result.records:
                sections.append(f"{label}: no hay registros.")
                continue
            lines = []
            for item in result.records:
                when = local_when(item.when)
                suffix = f" — {when}" if item.when else ""
                if item.location:
                    suffix += f" — {item.location}"
                lines.append(f"- {item.title}{suffix}")
            if result.truncated:
                lines.append("- Hay más resultados; se muestran los primeros.")
            sections.append(f"{label}:\\n" + "\\n".join(lines))
        return "\\n\\n".join(sections)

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
        if content.lstrip().startswith("/"):
            return None
        history_store = self._conversation_history_store
        normalized = content.casefold()
        needs_operational_context = (
            self._pending is not None
            or self._follow_up_week_query(content) is not None
            or self._DAY_FOLLOW_UP.fullmatch(content) is not None
            or self._follow_up_kind(content) is not None
            or any(hint in normalized for hint in self._OPERATIONAL_HINTS)
        )
        if history_store is not None and needs_operational_context:
            stored_history = history_store.get_history(self._conversation_id)
            self._history_for_current_turn = tuple(stored_history[-16:])
        try:
            result = self._handle(content)
        finally:
            self._history_for_current_turn = ()
        if result is not None and history_store is not None:
            history_store.append_turn(self._conversation_id, content, result)
        return result

    def _handle(self, content: str) -> str | None:
        if not isinstance(content, str) or not content.strip():
            return None
        if self._pending is not None:
            return self._confirm_pending(content)
        if content.lstrip().startswith("/"):
            return None
        if content.lstrip().startswith("/"):
            return None
        planned = self._execute_retrieval_plan(content)
        if planned is not None:
            return planned
        query_range = None
        query_context = self._query_context()
        day_match = self._DAY_FOLLOW_UP.fullmatch(content)
        kind_follow_up = self._follow_up_kind(content)
        intent = None
        if query_context is not None and day_match is not None:
            query_kind, week_expression, _ = query_context
            weekday_expression = day_match.group("weekday")
            try:
                query_range = self._weekday_range(week_expression, weekday_expression)
            except (AtlasError, ValueError) as exc:
                return f"No pude resolver ese día dentro del periodo consultado: {exc}"
            intent = OperationalIntent(query_kind, date_expression=weekday_expression)
            self._last_query_week_expression = week_expression
            self._last_query_date_expression = weekday_expression
        elif query_context is not None and kind_follow_up is not None:
            _, week_expression, previous_date_expression = query_context
            date_expression = previous_date_expression or week_expression
            try:
                if date_expression != week_expression:
                    query_range = self._weekday_range(week_expression, date_expression)
                else:
                    if self._date_resolver is None:
                        return "Para consultar fechas relativas configura ATLAS_TIMEZONE con una zona IANA."
                    query_range = self._date_resolver.resolve_date_range(week_expression)
            except (AtlasError, ValueError) as exc:
                return f"No pude recuperar el periodo de la consulta anterior: {exc}"
            intent = OperationalIntent(kind_follow_up, date_expression=date_expression)
            self._last_query_week_expression = week_expression
            self._last_query_date_expression = date_expression
        if intent is None:
            intent = self._follow_up_week_query(content)
        if intent is None:
            intent = self._explicit_week_query(content)
        if intent is None:
            normalized = content.casefold()
            if not any(hint in normalized for hint in self._OPERATIONAL_HINTS):
                self._last_query_kind = None
                self._last_query_week_expression = None
                self._last_query_date_expression = None
                return None
            try:
                intent = self._interpreter.interpret(content)
            except (AtlasError, ValueError) as exc:
                self._last_query_kind = None
                return f"No pude interpretar la solicitud: {exc}"
        if not isinstance(intent, OperationalIntent):
            self._last_query_kind = None
            return "El intérprete devolvió una propuesta inválida. No se realizó ningún cambio."
        if intent.action == "none":
            self._last_query_kind = None
            return None
        if intent.action == "clarification":
            self._last_query_kind = None
            return intent.clarification
        if intent.action not in {"list_events", "list_tasks"}:
            self._last_query_kind = None
            self._last_query_week_expression = None
            self._last_query_date_expression = None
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
                    start, end = query_range or self._date_resolver.resolve_date_range(intent.date_expression)
                    items = self._manager.list(kind="task", status="open", from_at=start, until_at=end)
                else:
                    items = self._manager.list(kind="task", status="open")
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude consultar las tareas: {exc}"
            self._last_query_kind = "list_tasks"
            if intent.date_expression and self._WEEK_EXPRESSION.fullmatch(intent.date_expression):
                self._last_query_week_expression = intent.date_expression
                self._last_query_date_expression = intent.date_expression
            return self._format_task_query(items, intent.date_expression, content)
        if intent.action == "list_events":
            try:
                if intent.date_expression:
                    if self._date_resolver is None:
                        return "Para consultar fechas relativas configura ATLAS_TIMEZONE con una zona IANA, por ejemplo America/Santo_Domingo."
                    start, end = query_range or self._date_resolver.resolve_date_range(intent.date_expression)
                    items = self._manager.list(kind="event", status="open", from_at=start, until_at=end)
                else:
                    items = self._manager.list_upcoming_events()
            except (AtlasError, ValueError, sqlite3.Error) as exc:
                return f"No pude consultar los eventos: {exc}"
            self._last_query_kind = "list_events"
            if intent.date_expression and self._WEEK_EXPRESSION.fullmatch(intent.date_expression):
                self._last_query_week_expression = intent.date_expression
                self._last_query_date_expression = intent.date_expression
            return self._format_event_query(items, intent.date_expression, content)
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
