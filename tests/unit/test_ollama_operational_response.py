"""Pruebas de redacción natural basada en resultados verificados de agenda."""

import unittest

from atlas.adapters.ollama_operational_response import OllamaOperationalResponseFormatter
from atlas.assistant.models import ConversationMessage, ConversationMessageRole
from atlas.core.errors import ContractError
from atlas.ports.llm import LLMResponse


class FakeProvider:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class OllamaOperationalResponseFormatterTests(unittest.TestCase):
    def test_formats_only_the_verified_event_facts(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "La próxima semana tienes tu cita el jueves a las diez."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Qué eventos tengo la próxima semana?",
            period="la próxima semana",
            timezone_name="America/Santo_Domingo",
            events=(
                {
                    "title": "cita en el dentista",
                    "when": "el jueves 3 de diciembre de 2026 a las 10:00 a. m.",
                    "location": "",
                },
            ),
        )

        self.assertEqual(result, "La próxima semana tienes tu cita el jueves a las diez.")
        self.assertEqual(len(provider.requests), 1)
        request = provider.requests[0]
        self.assertEqual(request.model, "test-model")
        self.assertEqual(request.temperature, 0.65)
        self.assertEqual(request.max_tokens, 384)
        self.assertIn("No inventes fechas", request.messages[0].content)
        self.assertIn("los eventos, citas y tareas pertenecen al usuario", request.messages[0].content)
        self.assertIn("No digas ni insinúes que Atlas tiene tareas", request.messages[0].content)
        self.assertIn("tienes", request.messages[0].content)
        self.assertIn("America/Santo_Domingo", request.messages[1].content)
        self.assertIn("cita en el dentista", request.messages[1].content)
        self.assertNotIn("entry_id", request.messages[1].content)

    def test_includes_conversation_history_for_natural_continuity(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "¡Sí, ya te lo había comentado!"),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Y para la próxima semana?",
            period="la próxima semana",
            timezone_name="America/Santo_Domingo",
            events=(),
            history=(
                ConversationMessage(ConversationMessageRole.USER, "¿Qué eventos tengo la próxima semana?"),
                ConversationMessage(ConversationMessageRole.ASSISTANT, "Tienes una cita el jueves a las diez."),
            ),
        )

        self.assertEqual(result, "¡Sí, ya te lo había comentado!")
        messages = provider.requests[0].messages
        self.assertEqual(messages[1].role.value, "user")
        self.assertIn("¿Qué eventos tengo la próxima semana?", messages[1].content)
        self.assertEqual(messages[2].role.value, "assistant")
        self.assertIn("Tienes una cita el jueves a las diez.", messages[2].content)
        self.assertEqual(messages[3].role.value, "user")
        self.assertIn("Hechos actuales verificados por Atlas", messages[3].content)

    def test_formats_verified_task_facts(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "Tienes pendiente pagar la factura mañana."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_tasks(
            question="¿Qué tareas vencen mañana?",
            period="mañana",
            timezone_name="America/Santo_Domingo",
            tasks=({
                "title": "Pagar factura",
                "when": "vence el lunes 30 de noviembre de 2026 a las 11:59 p. m.",
                "location": "",
            },),
        )

        self.assertEqual(result, "Tienes pendiente pagar la factura mañana.")
        self.assertIn('"tasks"', provider.requests[0].messages[-1].content)
        self.assertIn("Pagar factura", provider.requests[0].messages[-1].content)

    def test_event_response_is_scoped_to_events_even_when_history_mentions_tasks(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "No tienes ningún evento o tarea programada."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Y el miércoles?",
            period="miércoles",
            timezone_name="America/Santo_Domingo",
            events=(),
            history=(
                ConversationMessage(ConversationMessageRole.USER, "¿Y las tareas?"),
                ConversationMessage(ConversationMessageRole.ASSISTANT, "No tienes tareas pendientes."),
            ),
        )

        self.assertIsNone(result)
        request = provider.requests[0]
        self.assertIn("Categoría actual y exclusiva: eventos y citas", request.messages[-1].content)
        self.assertIn("No menciones, niegues, mezcles", request.messages[0].content)

    def test_task_response_is_scoped_to_tasks_even_when_history_mentions_events(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "No tienes tareas ni eventos pendientes."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_tasks(
            question="¿Y las tareas?",
            period="miércoles",
            timezone_name="America/Santo_Domingo",
            tasks=(),
            history=(
                ConversationMessage(ConversationMessageRole.USER, "¿Qué eventos tengo el jueves?"),
                ConversationMessage(ConversationMessageRole.ASSISTANT, "Tienes una cita el jueves."),
            ),
        )

        self.assertIsNone(result)
        request = provider.requests[0]
        self.assertIn("Categoría actual y exclusiva: tareas y pendientes", request.messages[-1].content)

    def test_event_response_rejects_task_category_leakage(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "No tienes tareas pendientes."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Qué eventos tengo?",
            period="",
            timezone_name="UTC",
            events=(),
        )

        self.assertIsNone(result)

    def test_task_response_rejects_event_category_leakage(self):
        provider = FakeProvider(
            LLMResponse("test", "test-model", "No tienes eventos programados."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_tasks(
            question="¿Qué tareas tengo?",
            period="",
            timezone_name="UTC",
            tasks=(),
        )

        self.assertIsNone(result)

    def test_valid_category_response_is_accepted_despite_other_category_in_history(self):
        cases = (
            (
                "events",
                "No tienes eventos programados para el miércoles.",
                "¿Qué eventos tengo el miércoles?",
                "No tienes tareas pendientes.",
            ),
            (
                "tasks",
                "No tienes tareas pendientes para el miércoles.",
                "¿Qué tareas tengo el miércoles?",
                "No tienes eventos programados.",
            ),
        )

        for category, answer, question, previous_answer in cases:
            with self.subTest(category=category):
                provider = FakeProvider(LLMResponse("test", "test-model", answer))
                formatter = OllamaOperationalResponseFormatter(provider, "test-model")
                history = (
                    ConversationMessage(ConversationMessageRole.USER, "Consulta anterior"),
                    ConversationMessage(ConversationMessageRole.ASSISTANT, previous_answer),
                )
                kwargs = {
                    "question": question,
                    "period": "miércoles",
                    "timezone_name": "America/Santo_Domingo",
                    "history": history,
                }
                if category == "events":
                    result = formatter.format_events(events=(), **kwargs)
                else:
                    result = formatter.format_tasks(tasks=(), **kwargs)
                self.assertEqual(result, answer)

    def test_truncated_generation_uses_caller_fallback(self):
        provider = FakeProvider(
            LLMResponse(
                "ollama",
                "test-model",
                "Tienes una cita el jueves 3 de diciembre a las 10",
                finish_reason="length",
            ),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Qué eventos tengo la próxima semana?",
            period="la próxima semana",
            timezone_name="America/Santo_Domingo",
            events=({
                "title": "Dentista",
                "when": "jueves 3 de diciembre de 2026 a las 10:00 a. m.",
                "location": "",
            },),
        )

        self.assertIsNone(result)

    def test_stop_finish_reason_keeps_generated_response(self):
        provider = FakeProvider(
            LLMResponse(
                "ollama",
                "test-model",
                "No tienes tareas pendientes para esta semana.",
                finish_reason="stop",
            ),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_tasks(
            question="¿Qué tareas tengo esta semana?",
            period="esta semana",
            timezone_name="America/Santo_Domingo",
            tasks=(),
        )

        self.assertEqual(result, "No tienes tareas pendientes para esta semana.")

    def test_empty_or_invalid_provider_response_uses_caller_fallback(self):
        provider = FakeProvider(object())
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")

        result = formatter.format_events(
            question="¿Qué eventos tengo?",
            period="",
            timezone_name="UTC",
            events=(),
        )

        self.assertIsNone(result)

    def test_rejects_event_facts_with_unexpected_fields(self):
        formatter = OllamaOperationalResponseFormatter(
            FakeProvider(LLMResponse("test", "test-model", "respuesta")),
            "test-model",
        )

        with self.assertRaises(ContractError):
            formatter.format_events(
                question="¿Qué eventos tengo?",
                period="",
                timezone_name="UTC",
                events=({"title": "Dentista", "when": "jueves", "location": "", "id": "secret"},),
            )

    def test_formats_combined_verified_event_and_task_facts(self):
        provider = FakeProvider(
            LLMResponse("ollama", "test-model", "El jueves tienes dentista y también pagar la factura."),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")
        result = formatter.format_combined(
            question="¿Qué eventos y tareas tengo el jueves?",
            period="el jueves",
            timezone_name="America/Santo_Domingo",
            events=({
                "title": "Dentista",
                "when": "jueves 3 de diciembre de 2026 a las 10:00 a. m.",
                "location": "Clínica",
            },),
            tasks=({
                "title": "Pagar factura",
                "when": "vence jueves 3 de diciembre de 2026 a las 11:59 p. m.",
                "location": "",
            },),
        )
        self.assertEqual(result, "El jueves tienes dentista y también pagar la factura.")
        facts = provider.requests[0].messages[-1].content
        self.assertIn('"events"', facts)
        self.assertIn('"tasks"', facts)
        self.assertIn("Dentista", facts)
        self.assertIn("Pagar factura", facts)

    def test_combined_truncated_generation_uses_caller_fallback(self):
        provider = FakeProvider(
            LLMResponse(
                "ollama", "test-model", "Tienes una cita y una tarea",
                finish_reason="length",
            ),
        )
        formatter = OllamaOperationalResponseFormatter(provider, "test-model")
        result = formatter.format_combined(
            question="¿Qué tengo?",
            period="",
            timezone_name="UTC",
            events=(),
            tasks=(),
        )
        self.assertIsNone(result)
