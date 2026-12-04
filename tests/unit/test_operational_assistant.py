"""Pruebas del flujo de propuesta y confirmación en consola."""
import unittest
from types import SimpleNamespace

from atlas.adapters.console_operational_assistant import ConsoleOperationalAssistant
from atlas.assistant.models import ConversationMessage, ConversationMessageRole
from atlas.personal_memory.operational_intents import OperationalIntent


class FakeManager:
    def __init__(self):
        self.created = []
        self.completed = []
        self.cancelled = []
        self.rescheduled = []
        self.items = []
        self.list_calls = []

    def create_task(self, title, *, due_at=None):
        item = SimpleNamespace(
            title=title, entry_id="task-1", due_at=due_at, starts_at=None, location="",
        )
        self.created.append(item)
        return item

    def complete_task(self, entry_id):
        item = next(item for item in self.items if item.entry_id == entry_id)
        item.status = "completed"
        self.completed.append(entry_id)
        return item

    def cancel_open_task(self, entry_id):
        item = next(item for item in self.items if item.entry_id == entry_id)
        if item.kind != "task" or item.status != "open":
            raise ValueError("solo se pueden cancelar tareas abiertas")
        item.status = "cancelled"
        self.cancelled.append(entry_id)
        return item

    def create_event(self, title, starts_at, *, location=""):
        item = SimpleNamespace(
            title=title, entry_id="event-1", due_at=None,
            starts_at=starts_at, location=location,
        )
        self.created.append(item)
        return item

    def reschedule_event(self, entry_id, starts_at):
        item = next(item for item in self.items if item.entry_id == entry_id)
        if item.kind != "event" or item.status != "open":
            raise ValueError("solo se pueden reprogramar eventos abiertos")
        item.starts_at = starts_at
        self.rescheduled.append((entry_id, starts_at))
        return item

    def list(self, *, kind=None, status=None, from_at=None, until_at=None):
        self.list_calls.append({
            "kind": kind, "status": status, "from_at": from_at, "until_at": until_at,
        })
        return tuple(item for item in self.items if kind is None or item.kind == kind)

    def list_upcoming_events(self):
        return tuple(item for item in self.items if getattr(item, "kind", None) == "event")


class FakeInterpreter:
    def __init__(self, *intents):
        self.intents = list(intents)
        self.calls = []

    def interpret(self, text):
        self.calls.append(text)
        return self.intents.pop(0)


class FakeDateResolver:
    timezone_name = "America/Santo_Domingo"

    def __init__(self, value):
        self.value = value
        self.expressions = []
        self.range_value = (value, value)

    def resolve(self, expression):
        self.expressions.append(expression)
        return self.value

    def resolve_due_date(self, expression):
        self.expressions.append(expression)
        return self.value

    def resolve_date_range(self, expression):
        self.expressions.append(expression)
        return self.range_value


class ConsoleOperationalAssistantTests(unittest.TestCase):
    def test_create_task_waits_for_explicit_confirmation(self):
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent("create_task", title="Comprar leche")),
        )
        proposal = assistant.handle("Recuérdame comprar leche")
        self.assertIn("¿Confirmas?", proposal)
        self.assertEqual(manager.created, [])
        result = assistant.handle("sí")
        self.assertIn("Tarea creada", result)
        self.assertEqual(manager.created[0].title, "Comprar leche")

    def test_relative_task_due_date_is_resolved_and_requires_confirmation(self):
        from datetime import datetime
        due = datetime.fromisoformat("2026-11-30T23:59:00-04:00")
        intent = OperationalIntent(
            "create_task", title="Pagar factura", time_expression="mañana",
        )
        manager = FakeManager()
        resolver = FakeDateResolver(due)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(intent), date_resolver=resolver,
        )
        proposal = assistant.handle("Recuérdame pagar factura mañana")
        self.assertIn("Vencimiento: 2026-11-30T23:59:00-04:00", proposal)
        self.assertIn("America/Santo_Domingo", proposal)
        self.assertEqual(manager.created, [])
        self.assertEqual(resolver.expressions, ["mañana"])
        result = assistant.handle("sí")
        self.assertIn("Tarea creada", result)
        self.assertEqual(manager.created[0].due_at, due)

    def test_absolute_task_due_date_is_kept_without_relative_resolver(self):
        from datetime import datetime
        due_text = "2026-12-01T23:59-04:00"
        intent = OperationalIntent(
            "create_task", title="Pagar factura", due_at=due_text,
        )
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        proposal = assistant.handle(f"Recuérdame pagar factura antes de {due_text}")
        self.assertIn("Vencimiento: 2026-12-01T23:59:00-04:00", proposal)
        self.assertEqual(manager.created, [])
        assistant.handle("sí")
        self.assertEqual(manager.created[0].due_at, datetime.fromisoformat(due_text))

    def test_relative_task_due_date_without_timezone_fails_closed(self):
        intent = OperationalIntent(
            "create_task", title="Pagar factura", time_expression="mañana",
        )
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        result = assistant.handle("Recuérdame pagar factura mañana")
        self.assertIn("ATLAS_TIMEZONE", result)
        self.assertEqual(manager.created, [])

    def test_create_event_waits_for_explicit_confirmation(self):
        from datetime import datetime
        intent = OperationalIntent(
            "create_event", title="Dentista",
            starts_at="2026-12-01T09:00-04:00", location="Clínica",
        )
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        proposal = assistant.handle("Agenda dentista 2026-12-01T09:00-04:00")
        self.assertIn("¿Confirmas?", proposal)
        self.assertEqual(manager.created, [])
        result = assistant.handle("confirmo")
        self.assertIn("Evento creado", result)
        self.assertEqual(manager.created[0].starts_at, datetime.fromisoformat(intent.starts_at))
        self.assertEqual(manager.created[0].location, "Clínica")

    def test_relative_event_is_resolved_and_requires_confirmation(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-11-30T09:00-04:00")
        intent = OperationalIntent(
            "create_event", title="Dentista",
            time_expression="mañana a las nueve",
        )
        manager = FakeManager()
        resolver = FakeDateResolver(start)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(intent), date_resolver=resolver,
        )
        proposal = assistant.handle("Agenda dentista mañana a las nueve")
        self.assertIn("2026-11-30T09:00:00-04:00", proposal)
        self.assertIn("America/Santo_Domingo", proposal)
        self.assertEqual(manager.created, [])
        self.assertEqual(resolver.expressions, ["mañana a las nueve"])
        result = assistant.handle("sí")
        self.assertIn("Evento creado", result)
        self.assertEqual(manager.created[0].starts_at, start)

    def test_relative_event_without_configured_timezone_fails_closed(self):
        intent = OperationalIntent(
            "create_event", title="Dentista",
            time_expression="mañana a las nueve",
        )
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        result = assistant.handle("Agenda dentista mañana a las nueve")
        self.assertIn("ATLAS_TIMEZONE", result)
        self.assertEqual(manager.created, [])

    def test_declining_proposal_does_not_write(self):
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent("create_task", title="Pagar factura")),
        )
        assistant.handle("Crea una tarea para pagar factura")
        result = assistant.handle("no")
        self.assertIn("No se realizó ningún cambio", result)
        self.assertEqual(manager.created, [])

    def test_pending_proposal_cannot_be_replaced_by_new_message(self):
        manager = FakeManager()
        interpreter = FakeInterpreter(
            OperationalIntent("create_task", title="Comprar leche"),
            OperationalIntent("create_task", title="Comprar pan"),
        )
        assistant = ConsoleOperationalAssistant(manager, interpreter)
        assistant.handle("Recuérdame comprar leche")
        result = assistant.handle("mejor comprar pan")
        self.assertIn("propuesta pendiente", result)
        self.assertEqual(manager.created, [])
        self.assertEqual(len(interpreter.calls), 1)

    def test_complete_task_requires_confirmation_and_uses_exact_title_match(self):
        task = SimpleNamespace(
            kind="task", status="open", title="Pagar factura",
            entry_id="task-42", due_at=None, starts_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(task)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "complete_task", title="Pagar factura",
            )),
        )
        proposal = assistant.handle("Marca la tarea Pagar factura como completada")
        self.assertIn("Completar tarea", proposal)
        self.assertIn("task-42", proposal)
        self.assertIn("¿Confirmas?", proposal)
        self.assertEqual(manager.completed, [])
        result = assistant.handle("sí")
        self.assertIn("Tarea completada", result)
        self.assertEqual(manager.completed, ["task-42"])
        self.assertEqual(task.status, "completed")

    def test_declining_task_completion_does_not_mutate(self):
        task = SimpleNamespace(
            kind="task", status="open", title="Comprar leche",
            entry_id="task-7", due_at=None, starts_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(task)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "complete_task", title="Comprar leche",
            )),
        )
        assistant.handle("Completa la tarea Comprar leche")
        result = assistant.handle("no")
        self.assertIn("No se realizó ningún cambio", result)
        self.assertEqual(manager.completed, [])
        self.assertEqual(task.status, "open")

    def test_complete_task_requires_unique_exact_open_title(self):
        manager = FakeManager()
        manager.items.extend([
            SimpleNamespace(kind="task", status="open", title="Pagar factura",
                            entry_id="task-1", due_at=None, starts_at=None, location=""),
            SimpleNamespace(kind="task", status="open", title="Pagar factura",
                            entry_id="task-2", due_at=None, starts_at=None, location=""),
        ])
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "complete_task", title="Pagar factura",
            )),
        )
        result = assistant.handle("Completa Pagar factura")
        self.assertIn("varias tareas", result)
        self.assertEqual(manager.completed, [])

    def test_complete_task_does_not_use_partial_title_match(self):
        manager = FakeManager()
        manager.items.append(SimpleNamespace(
            kind="task", status="open", title="Pagar factura de luz",
            entry_id="task-1", due_at=None, starts_at=None, location="",
        ))
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "complete_task", title="Pagar factura",
            )),
        )
        result = assistant.handle("Completa Pagar factura")
        self.assertIn("No encontré", result)
        self.assertEqual(manager.completed, [])

    def test_cancel_task_requires_confirmation_and_exact_unique_title(self):
        task = SimpleNamespace(
            kind="task", status="open", title="Pagar factura",
            entry_id="task-52", due_at=None, starts_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(task)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "cancel_task", title="Pagar factura",
            )),
        )
        proposal = assistant.handle("Cancela la tarea Pagar factura")
        self.assertIn("Cancelar tarea", proposal)
        self.assertIn("task-52", proposal)
        self.assertIn("¿Confirmas?", proposal)
        self.assertEqual(manager.cancelled, [])
        result = assistant.handle("sí")
        self.assertIn("Tarea cancelada", result)
        self.assertEqual(manager.cancelled, ["task-52"])
        self.assertEqual(task.status, "cancelled")

    def test_declining_task_cancellation_does_not_mutate(self):
        task = SimpleNamespace(
            kind="task", status="open", title="Comprar leche",
            entry_id="task-8", due_at=None, starts_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(task)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "cancel_task", title="Comprar leche",
            )),
        )
        assistant.handle("Cancela Comprar leche")
        result = assistant.handle("no")
        self.assertIn("No se realizó ningún cambio", result)
        self.assertEqual(manager.cancelled, [])
        self.assertEqual(task.status, "open")

    def test_cancel_task_revalidates_open_status_after_confirmation_preview(self):
        task = SimpleNamespace(
            kind="task", status="open", title="Pagar factura",
            entry_id="task-53", due_at=None, starts_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(task)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "cancel_task", title="Pagar factura",
            )),
        )
        proposal = assistant.handle("Cancela la tarea Pagar factura")
        self.assertIn("¿Confirmas?", proposal)
        task.status = "completed"
        result = assistant.handle("sí")
        self.assertIn("No se pudo guardar", result)
        self.assertEqual(manager.cancelled, [])
        self.assertEqual(task.status, "completed")

    def test_cancel_task_requires_unique_exact_open_title(self):
        manager = FakeManager()
        manager.items.extend([
            SimpleNamespace(kind="task", status="open", title="Pagar factura",
                            entry_id="task-1", due_at=None, starts_at=None, location=""),
            SimpleNamespace(kind="task", status="open", title="Pagar factura",
                            entry_id="task-2", due_at=None, starts_at=None, location=""),
        ])
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "cancel_task", title="Pagar factura",
            )),
        )
        result = assistant.handle("Cancela Pagar factura")
        self.assertIn("varias tareas", result)
        self.assertEqual(manager.cancelled, [])

    def test_cancel_task_does_not_use_partial_title_match(self):
        manager = FakeManager()
        manager.items.append(SimpleNamespace(
            kind="task", status="open", title="Pagar factura de luz",
            entry_id="task-1", due_at=None, starts_at=None, location="",
        ))
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "cancel_task", title="Pagar factura",
            )),
        )
        result = assistant.handle("Cancela Pagar factura")
        self.assertIn("No encontré", result)
        self.assertEqual(manager.cancelled, [])

    def test_list_tasks_is_read_only(self):
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent("list_tasks")),
        )
        result = assistant.handle("¿Qué tareas tengo?")
        self.assertIn("No tienes tareas pendientes", result)
        self.assertEqual(manager.created, [])

    def test_list_tasks_for_relative_day_uses_bounded_local_range(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-01T00:00:00-04:00")
        manager = FakeManager()
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "list_tasks", date_expression="mañana",
            )), date_resolver=resolver,
        )
        result = assistant.handle("¿Qué tareas vencen mañana?")
        self.assertIn("No tienes tareas pendientes para mañana", result)
        self.assertEqual(resolver.expressions, ["mañana"])
        self.assertEqual(manager.list_calls[0], {
            "kind": "task", "status": "open", "from_at": start, "until_at": end,
        })
        self.assertEqual(manager.created, [])

    def test_list_events_for_relative_day_uses_bounded_local_range(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-12-04T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-05T00:00:00-04:00")
        manager = FakeManager()
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "list_events", date_expression="el viernes",
            )), date_resolver=resolver,
        )
        result = assistant.handle("¿Qué eventos tengo el viernes?")
        self.assertIn("No tienes eventos programados para el viernes", result)
        self.assertEqual(manager.list_calls[0]["kind"], "event")
        self.assertEqual(manager.list_calls[0]["from_at"], start)
        self.assertEqual(manager.list_calls[0]["until_at"], end)

    def test_list_tasks_for_week_passes_monday_to_monday_range(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-11-23T00:00:00-04:00")
        end = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        manager = FakeManager()
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "list_tasks", date_expression="esta semana",
            )), date_resolver=resolver,
        )
        result = assistant.handle("¿Qué tareas vencen esta semana?")
        self.assertIn("No tienes tareas pendientes para esta semana", result)
        self.assertEqual(manager.list_calls[0]["from_at"], start)
        self.assertEqual(manager.list_calls[0]["until_at"], end)
        self.assertEqual(manager.created, [])

    def test_list_events_for_next_week_passes_monday_to_monday_range(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        manager = FakeManager()
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "list_events", date_expression="la próxima semana",
            )), date_resolver=resolver,
        )
        result = assistant.handle("¿Qué eventos tengo la próxima semana?")
        self.assertIn("No tienes eventos programados para la próxima semana", result)
        self.assertEqual(manager.list_calls[0]["from_at"], start)
        self.assertEqual(manager.list_calls[0]["until_at"], end)
        self.assertEqual(manager.created, [])

    def test_explicit_weekly_event_query_does_not_depend_on_model_classification(self):
        from datetime import datetime
        manager = FakeManager()
        interpreter = FakeInterpreter()
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(manager, interpreter, date_resolver=resolver)

        result = assistant.handle("¿Qué eventos tengo la próxima semana?")

        self.assertIn("No tienes eventos programados para la próxima semana", result)
        self.assertEqual(interpreter.calls, [])
        self.assertEqual(resolver.expressions, ["la próxima semana"])
        self.assertEqual(manager.list_calls[0]["kind"], "event")

    def test_weekly_event_creation_is_not_treated_as_a_read_query(self):
        manager = FakeManager()
        interpreter = FakeInterpreter(OperationalIntent(
            "clarification", clarification="¿Qué día y hora quieres para el evento?",
        ))
        assistant = ConsoleOperationalAssistant(manager, interpreter)

        result = assistant.handle("Crea un evento para la próxima semana")

        self.assertIn("¿Qué día y hora", result)
        self.assertEqual(interpreter.calls, ["Crea un evento para la próxima semana"])
        self.assertEqual(manager.list_calls, [])
        self.assertEqual(manager.created, [])

    def test_weekly_follow_up_keeps_previous_event_query_context(self):
        from datetime import datetime
        manager = FakeManager()
        interpreter = FakeInterpreter()
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(manager, interpreter, date_resolver=resolver)

        assistant.handle("¿Qué eventos tengo esta semana?")
        result = assistant.handle("¿Y para la proxima semana?")

        self.assertIn("No tienes eventos programados para la próxima semana", result)
        self.assertEqual(interpreter.calls, [])
        self.assertEqual(resolver.expressions, ["esta semana", "la proxima semana"])
        self.assertEqual([call["kind"] for call in manager.list_calls], ["event", "event"])

    def test_weekday_follow_up_and_task_switch_reuse_selected_weekday(self):
        from datetime import datetime
        manager = FakeManager()
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(), date_resolver=resolver,
        )

        assistant.handle("¿Qué eventos tengo la próxima semana?")
        assistant.handle("¿Y el miércoles?")
        assistant.handle("¿Y las tareas?")

        wednesday_start = datetime.fromisoformat("2026-12-02T00:00:00-04:00")
        thursday_start = datetime.fromisoformat("2026-12-03T00:00:00-04:00")
        self.assertEqual(
            [(call["kind"], call["from_at"], call["until_at"]) for call in manager.list_calls],
            [
                ("event", start, end),
                ("event", wednesday_start, thursday_start),
                ("task", wednesday_start, thursday_start),
            ],
        )

    def test_weekday_follow_up_recovers_week_context_from_persisted_history(self):
        from datetime import datetime
        manager = FakeManager()
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)

        class HistoryStore:
            def get_history(self, conversation_id):
                return (
                    ConversationMessage(
                        ConversationMessageRole.USER,
                        "¿Qué eventos tengo la próxima semana?",
                    ),
                    ConversationMessage(
                        ConversationMessageRole.ASSISTANT,
                        "Tienes una cita el jueves.",
                    ),
                )

            def append_turn(self, conversation_id, user_content, assistant_content):
                return None

        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(), date_resolver=resolver,
            conversation_history_store=HistoryStore(), conversation_id="conversation-1",
        )

        result = assistant.handle("¿Y el miércoles?")

        self.assertIn("No tienes eventos programados", result)
        self.assertEqual(manager.list_calls[0]["kind"], "event")
        self.assertEqual(
            manager.list_calls[0]["from_at"],
            datetime.fromisoformat("2026-12-02T00:00:00-04:00"),
        )
        self.assertEqual(
            manager.list_calls[0]["until_at"],
            datetime.fromisoformat("2026-12-03T00:00:00-04:00"),
        )

    def test_event_query_uses_natural_local_time_without_technical_ids(self):
        from datetime import datetime
        manager = FakeManager()
        event = SimpleNamespace(
            kind="event", status="open", title="cita en el dentista",
            entry_id="event-1", starts_at=datetime.fromisoformat("2026-12-03T14:00:00+00:00"),
            due_at=None, location="",
        )
        manager.items.append(event)
        start = datetime.fromisoformat("2026-11-30T00:00:00-04:00")
        end = datetime.fromisoformat("2026-12-07T00:00:00-04:00")
        resolver = FakeDateResolver(start)
        resolver.range_value = (start, end)
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(), date_resolver=resolver)

        result = assistant.handle("¿Qué eventos tengo la próxima semana?")

        self.assertIn("jueves 3 de diciembre de 2026", result)
        self.assertIn("10:00 a. m.", result)
        self.assertNotIn("event-1", result)
        self.assertNotIn("+00:00", result)

    def test_relative_day_query_without_timezone_fails_closed(self):
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(
            manager, FakeInterpreter(OperationalIntent(
                "list_tasks", date_expression="mañana",
            )),
        )
        result = assistant.handle("¿Qué tareas vencen mañana?")
        self.assertIn("ATLAS_TIMEZONE", result)
        self.assertEqual(manager.list_calls, [])

    def test_general_conversation_skips_intent_model_call(self):
        manager = FakeManager()
        interpreter = FakeInterpreter()
        assistant = ConsoleOperationalAssistant(manager, interpreter)
        self.assertIsNone(assistant.handle("Hola, ¿cómo estás?"))
        self.assertEqual(interpreter.calls, [])



    def test_reschedule_event_requires_exact_unique_match_and_confirmation(self):
        from datetime import datetime
        old_start = datetime.fromisoformat("2026-12-01T09:00:00-04:00")
        new_start = datetime.fromisoformat("2026-12-02T10:00:00-04:00")
        event = SimpleNamespace(kind="event", status="open", title="Dentista", entry_id="event-42", starts_at=old_start, due_at=None, location="Clínica")
        manager = FakeManager()
        manager.items.append(event)
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(OperationalIntent("reschedule_event", title="Dentista", starts_at="2026-12-02T10:00:00-04:00")))
        proposal = assistant.handle("Reprograma Dentista para 2026-12-02T10:00:00-04:00")
        self.assertIn("Actual: 2026-12-01T09:00:00-04:00", proposal)
        self.assertIn("Nuevo inicio: 2026-12-02T10:00:00-04:00", proposal)
        self.assertIn("event-42", proposal)
        self.assertEqual(manager.rescheduled, [])
        self.assertIn("Evento reprogramado", assistant.handle("sí"))
        self.assertEqual(manager.rescheduled, [("event-42", new_start)])

    def test_reschedule_event_relative_time_uses_resolver_and_decline_does_not_write(self):
        from datetime import datetime
        old_start = datetime.fromisoformat("2026-12-01T09:00:00-04:00")
        new_start = datetime.fromisoformat("2026-12-02T10:00:00-04:00")
        event = SimpleNamespace(kind="event", status="open", title="Dentista", entry_id="event-42", starts_at=old_start, due_at=None, location="")
        manager = FakeManager()
        manager.items.append(event)
        resolver = FakeDateResolver(new_start)
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(OperationalIntent("reschedule_event", title="Dentista", time_expression="mañana a las diez")), date_resolver=resolver)
        proposal = assistant.handle("Reprograma Dentista para mañana a las diez")
        self.assertIn("America/Santo_Domingo", proposal)
        self.assertEqual(resolver.expressions, ["mañana a las diez"])
        self.assertIn("No se realizó ningún cambio", assistant.handle("no"))
        self.assertEqual(manager.rescheduled, [])

    def test_reschedule_event_rejects_missing_duplicate_or_closed_matches(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-12-01T09:00:00-04:00")
        intent = OperationalIntent("reschedule_event", title="Dentista", starts_at="2026-12-02T10:00:00-04:00")
        first = SimpleNamespace(kind="event", status="open", title="Dentista", entry_id="event-1", starts_at=start, due_at=None, location="")
        manager = FakeManager()
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        self.assertIn("No encontré", assistant.handle("Reprograma Dentista para 2026-12-02T10:00:00-04:00"))
        manager.items.extend([first, SimpleNamespace(kind="event", status="open", title="Dentista", entry_id="event-2", starts_at=start, due_at=None, location="")])
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        self.assertIn("varios eventos", assistant.handle("Reprograma Dentista para 2026-12-02T10:00:00-04:00"))
        manager.items = [SimpleNamespace(kind="event", status="cancelled", title="Dentista", entry_id="event-1", starts_at=start, due_at=None, location="")]
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(intent))
        self.assertIn("No encontré", assistant.handle("Reprograma Dentista para 2026-12-02T10:00:00-04:00"))

    def test_reschedule_event_relative_time_without_timezone_fails_closed(self):
        from datetime import datetime
        event = SimpleNamespace(kind="event", status="open", title="Dentista", entry_id="event-42", starts_at=datetime.fromisoformat("2026-12-01T09:00:00-04:00"), due_at=None, location="")
        manager = FakeManager()
        manager.items.append(event)
        assistant = ConsoleOperationalAssistant(manager, FakeInterpreter(OperationalIntent("reschedule_event", title="Dentista", time_expression="mañana a las diez")))
        self.assertIn("ATLAS_TIMEZONE", assistant.handle("Reprograma Dentista para mañana a las diez"))
        self.assertEqual(manager.rescheduled, [])


    def test_reschedule_event_revalidates_open_status_when_confirmed(self):
        from datetime import datetime
        event = SimpleNamespace(
            kind="event", status="open", title="Dentista", entry_id="event-42",
            starts_at=datetime.fromisoformat("2026-12-01T09:00:00-04:00"),
            due_at=None, location="",
        )
        manager = FakeManager()
        manager.items.append(event)
        assistant = ConsoleOperationalAssistant(
            manager,
            FakeInterpreter(OperationalIntent(
                "reschedule_event", title="Dentista",
                starts_at="2026-12-02T10:00:00-04:00",
            )),
        )
        self.assertIn("¿Confirmas?", assistant.handle(
            "Reprograma Dentista para 2026-12-02T10:00:00-04:00",
        ))
        event.status = "cancelled"
        self.assertIn("No se pudo guardar la propuesta:", assistant.handle("sí"))
        self.assertEqual(manager.rescheduled, [])

if __name__ == "__main__":
    unittest.main()
