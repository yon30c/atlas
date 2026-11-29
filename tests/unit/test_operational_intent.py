"""Pruebas del contrato de intenciones operativas en lenguaje natural."""
import unittest

from atlas.adapters.ollama_operational_intent import OllamaOperationalIntentInterpreter
from atlas.core.errors import ContractError
from atlas.personal_memory.operational_intents import OperationalIntent
from atlas.ports.llm import LLMRequest, LLMResponse


class FakeProvider:
    def __init__(self, content):
        self.content = content
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return LLMResponse("test", request.model, self.content)


class OperationalIntentTests(unittest.TestCase):
    def test_list_query_date_expression_must_be_literal(self):
        raw = '{"action":"list_tasks","title":"","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":"mañana"}'
        intent = OperationalIntent.from_json(
            raw, user_text="¿Qué tareas vencen mañana?",
        )
        self.assertEqual(intent.date_expression, "mañana")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="¿Qué tareas vencen el viernes?",
            )

    def test_weekly_query_expression_must_be_literal(self):
        raw = '{"action":"list_events","title":"","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":"la próxima semana"}'
        intent = OperationalIntent.from_json(
            raw, user_text="¿Qué eventos tengo la próxima semana?",
        )
        self.assertEqual(intent.date_expression, "la próxima semana")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="¿Qué eventos tengo esta semana?",
            )

    def test_list_query_rejects_non_date_fields(self):
        with self.assertRaises(ContractError):
            OperationalIntent(
                "list_tasks", title="no permitido", date_expression="mañana",
            )

    def test_complete_task_requires_literal_title_and_no_other_fields(self):
        raw = '{"action":"complete_task","title":"Pagar factura","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Marca la tarea Pagar factura como completada",
        )
        self.assertEqual(intent.action, "complete_task")
        self.assertEqual(intent.title, "Pagar factura")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Marca la tarea de electricidad como completada",
            )
        with self.assertRaises(ContractError):
            OperationalIntent(
                "complete_task", title="Pagar factura", due_at="mañana",
            )

    def test_cancel_task_requires_literal_title_and_no_other_fields(self):
        raw = '{"action":"cancel_task","title":"Pagar factura","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Cancela la tarea Pagar factura",
        )
        self.assertEqual(intent.action, "cancel_task")
        self.assertEqual(intent.title, "Pagar factura")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Cancela la tarea de electricidad",
            )
        with self.assertRaises(ContractError):
            OperationalIntent(
                "cancel_task", title="Pagar factura", location="Casa",
            )

    def test_create_task_intent_is_parsed(self):
        raw = '{"action":"create_task","title":"Comprar leche","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(raw, user_text="Recuérdame comprar leche")
        self.assertEqual(intent.action, "create_task")
        self.assertEqual(intent.title, "Comprar leche")

    def test_event_requires_explicit_offset_and_literal_source_date(self):
        raw = '{"action":"create_event","title":"Dentista","starts_at":"2026-12-01T09:00-04:00","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Agenda dentista 2026-12-01T09:00-04:00",
        )
        self.assertEqual(intent.action, "create_event")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="Agenda dentista mañana a las nueve")

    def test_model_cannot_invent_event_location(self):
        raw = '{"action":"create_event","title":"Dentista","starts_at":"2026-12-01T09:00-04:00","time_expression":"","due_at":"","location":"Clínica Central","clarification":"","date_expression":""}'
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Agenda dentista 2026-12-01T09:00-04:00",
            )

    def test_relative_event_expression_must_be_literal(self):
        raw = '{"action":"create_event","title":"Dentista","starts_at":"","time_expression":"mañana a las nueve","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Agenda dentista mañana a las nueve",
        )
        self.assertEqual(intent.time_expression, "mañana a las nueve")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Agenda dentista el viernes por la tarde",
            )

    def test_relative_task_due_date_must_be_literal(self):
        raw = '{"action":"create_task","title":"Pagar factura","starts_at":"","time_expression":"mañana","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Recuérdame pagar factura mañana",
        )
        self.assertEqual(intent.time_expression, "mañana")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Recuérdame pagar factura el viernes",
            )

    def test_absolute_task_due_date_requires_offset_and_literal_source(self):
        raw = '{"action":"create_task","title":"Pagar factura","starts_at":"","time_expression":"","due_at":"2026-12-01T23:59-04:00","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(
            raw, user_text="Recuérdame pagar factura antes de 2026-12-01T23:59-04:00",
        )
        self.assertEqual(intent.due_at, "2026-12-01T23:59-04:00")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Recuérdame pagar factura mañana",
            )

    def test_absolute_task_due_date_without_offset_is_rejected(self):
        raw = '{"action":"create_task","title":"Pagar factura","starts_at":"","time_expression":"","due_at":"2026-12-01T23:59","location":"","clarification":"","date_expression":""}'
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(
                raw, user_text="Recuérdame pagar factura antes de 2026-12-01T23:59",
            )

    def test_task_cannot_mix_two_due_date_fields(self):
        with self.assertRaises(ContractError):
            OperationalIntent(
                "create_task", title="Pagar factura",
                due_at="2026-12-01T23:59-04:00", time_expression="mañana",
            )

    def test_event_without_offset_is_rejected(self):
        raw = '{"action":"create_event","title":"Dentista","starts_at":"2026-12-01T09:00","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="Dentista 2026-12-01T09:00")

    def test_unknown_or_extra_fields_are_rejected(self):
        raw = '{"action":"create_task","title":"x","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","sql":"DELETE"}'
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="crear tarea x")

    def test_interpreter_uses_json_request_and_closed_prompt(self):
        raw = '{"action":"list_tasks","title":"","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        provider = FakeProvider(raw)
        intent = OllamaOperationalIntentInterpreter(provider, "test-model").interpret(
            "¿Qué tareas tengo?",
        )
        self.assertEqual(intent.action, "list_tasks")
        self.assertEqual(len(provider.requests), 1)
        request = provider.requests[0]
        self.assertIsInstance(request, LLMRequest)
        self.assertEqual(request.temperature, 0.0)
        self.assertIn("Devuelve exclusivamente", request.messages[0].content)
        self.assertIn("complete_task", request.messages[0].content)
        self.assertIn("cancel_task", request.messages[0].content)
        self.assertIn("reschedule_event", request.messages[0].content)

    def test_malformed_model_output_fails_closed(self):
        provider = FakeProvider("No puedo ayudar con eso")
        intent = OllamaOperationalIntentInterpreter(provider, "test-model").interpret(
            "Crea una tarea",
        )
        self.assertEqual(intent.action, "clarification")
        self.assertIn("No se realizó ningún cambio", intent.clarification)



    def test_reschedule_event_requires_literal_title_and_new_time(self):
        raw = '{"action":"reschedule_event","title":"Dentista","starts_at":"2026-12-02T10:00-04:00","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(raw, user_text="Reprograma Dentista para 2026-12-02T10:00-04:00")
        self.assertEqual(intent.action, "reschedule_event")
        self.assertEqual(intent.title, "Dentista")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="Reprograma la cita para 2026-12-02T10:00-04:00")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="Reprograma Dentista para mañana")

    def test_reschedule_event_accepts_literal_relative_time_only(self):
        raw = '{"action":"reschedule_event","title":"Dentista","starts_at":"","time_expression":"mañana a las diez","due_at":"","location":"","clarification":"","date_expression":""}'
        intent = OperationalIntent.from_json(raw, user_text="Reprograma Dentista para mañana a las diez")
        self.assertEqual(intent.time_expression, "mañana a las diez")
        with self.assertRaises(ContractError):
            OperationalIntent.from_json(raw, user_text="Reprograma Dentista para el viernes")

    def test_reschedule_event_rejects_missing_or_multiple_new_time_fields(self):
        with self.assertRaises(ContractError):
            OperationalIntent("reschedule_event", title="Dentista")
        with self.assertRaises(ContractError):
            OperationalIntent("reschedule_event", title="Dentista", starts_at="2026-12-02T10:00-04:00", time_expression="mañana a las diez")
        with self.assertRaises(ContractError):
            OperationalIntent("reschedule_event", title="Dentista", starts_at="2026-12-02T10:00")

if __name__ == "__main__":
    unittest.main()
