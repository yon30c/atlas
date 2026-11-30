"""Pruebas de la composición local de Atlas."""

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas.adapters.system_clock import SystemClock
from atlas.assistant.local_console import LocalConsoleRequestFactory, LocalModeResponseGenerator
from atlas.assistant.models import AssistantRequest, AssistantResponseKind
from atlas.cli import main
from atlas.core.errors import ContractError
from atlas.core.identity import IdentityKind, IdentityStatus
from atlas.ports.llm import LLMResponse


class FixedClock:
    def __init__(self, value):
        self.value = value

    def now(self):
        return self.value


class LocalConsoleCompositionTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 14, 14, 0, tzinfo=timezone.utc)
        self.clock = FixedClock(self.now)

    def test_system_clock_returns_utc_aware_datetime(self):
        now = SystemClock().now()
        self.assertIsNotNone(now.tzinfo)
        self.assertEqual(now.utcoffset().total_seconds(), 0)

    def test_factory_builds_local_user_context(self):
        factory = LocalConsoleRequestFactory(self.clock, user_id="greed")
        request = factory.create("Hola, Atlas")
        self.assertIsInstance(request, AssistantRequest)
        self.assertEqual(request.content, "Hola, Atlas")
        self.assertEqual(request.received_at, self.now)
        self.assertEqual(request.context.created_at, self.now)
        self.assertEqual(request.context.user_id, "local:greed")
        self.assertEqual(request.context.actor.identity_id, "local-user:greed")
        self.assertIs(request.context.actor.kind, IdentityKind.USER)
        self.assertIs(request.context.actor.status, IdentityStatus.ACTIVE)
        self.assertEqual(request.context.origin, "console")
        self.assertEqual(request.context.environment, "local")
        self.assertEqual(request.context.purpose, "local_conversation")
        self.assertEqual(request.context.classification, "internal")
        self.assertIsNone(request.context.delegation)
        self.assertIsNone(request.context.project_id)

    def test_factory_accepts_persisted_conversation_id(self):
        factory = LocalConsoleRequestFactory(
            self.clock, user_id="greed", conversation_id="persisted-id",
        )
        self.assertEqual(factory.create("Hola").conversation_id, "persisted-id")

    def test_factory_rejects_empty_persisted_conversation_id(self):
        with self.assertRaises(ContractError):
            LocalConsoleRequestFactory(self.clock, user_id="greed", conversation_id=" ")

    def test_factory_correlates_requests_and_keeps_conversation_id(self):
        factory = LocalConsoleRequestFactory(self.clock, user_id="greed")
        first = factory.create("Uno")
        second = factory.create("Dos")
        self.assertNotEqual(first.request_id, second.request_id)
        self.assertEqual(first.context.correlation_id, first.request_id)
        self.assertEqual(second.context.correlation_id, second.request_id)
        self.assertEqual(first.conversation_id, second.conversation_id)

    def test_local_generator_does_not_claim_to_be_an_llm(self):
        factory = LocalConsoleRequestFactory(self.clock, user_id="greed")
        request = factory.create("¿Qué puedes hacer?")
        kind, content = LocalModeResponseGenerator().generate(request)
        self.assertIs(kind, AssistantResponseKind.INFORMATIONAL)
        self.assertIn("Todavía no tengo conectado un modelo", content)
        self.assertIn("no puedo interpretar solicitudes", content)

    def test_main_runs_a_complete_local_terminal_session(self):
        inputs = iter(["Hola, Atlas", "salir"])
        output = []
        written = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {"ATLAS_MODE": "offline"}):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    write_fn=written.append,
                    user_id="test-user",
                    conversation_db_path=database_path,
                )
        self.assertEqual(output[0], "Atlas> Atlas está listo. Escribe '/help' para ver los comandos.")
        self.assertIn("modelo de lenguaje", "".join(written))
        self.assertEqual(output[-1], "Atlas> Hasta luego.")

    def test_main_supplies_saved_personal_memory_to_ollama(self):
        class CapturingProvider:
            def __init__(self):
                self.requests = []

            def generate(self, request):
                self.requests.append(request)
                content = "Tu servidor se llama greed."
                return LLMResponse(
                    provider="test", model="test-model", content=content,
                )

        provider = CapturingProvider()
        inputs = iter([
            "/remember Mi servidor principal se llama greed.",
            "¿Cómo se llama mi servidor principal?",
            "/exit",
        ])
        output = []
        written = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {"ATLAS_MODE": ""}):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    write_fn=written.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )

        self.assertEqual(len(provider.requests), 1)
        system_messages = [
            message.content for message in provider.requests[0].messages
            if message.role.value == "system"
        ]
        self.assertEqual(len(system_messages), 2)
        self.assertIn("Mi servidor principal se llama greed.", system_messages[1])
        self.assertIn("Tu servidor se llama greed.", "".join(written))

    def test_main_composes_explicit_personal_memory_commands(self):
        inputs = iter([
            "/remember Mi ciudad es Santiago.",
            "/memories Santiago",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            memory_path = database_path.with_name("personal-memory.sqlite3")
            with patch.dict(os.environ, {"ATLAS_MODE": "offline"}):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    conversation_db_path=database_path,
                )
            self.assertTrue(memory_path.is_file())
            self.assertEqual(memory_path.stat().st_mode & 0o777, 0o600)
        self.assertTrue(any("Recuerdo guardado" in item for item in output))
        self.assertTrue(any("Mi ciudad es Santiago." in item for item in output))

    def test_main_answers_weekly_event_query_naturally(self):
        class ResponseProvider:
            def __init__(self):
                self.requests = []
                self.responses = [
                    "{\"protocol\":\"atlas-retrieval-plan/1\",\"outcome\":\"retrieve\",\"requests\":[{\"capability\":\"events.search\",\"arguments\":{\"time_range\":{\"kind\":\"relative_expression\",\"text\":\"la próxima semana\"},\"limit\":20}}],\"clarification\":null}",
                    "La próxima semana tienes una cita con el dentista el jueves 3 de diciembre a las diez de la mañana.",
                    "{\"protocol\":\"atlas-retrieval-plan/1\",\"outcome\":\"retrieve\",\"requests\":[{\"capability\":\"events.search\",\"arguments\":{\"time_range\":{\"kind\":\"relative_expression\",\"text\":\"la próxima semana\"},\"limit\":20}}],\"clarification\":null}",
                    "¡Sí, ya te lo había comentado! El jueves a las diez tienes tu cita con el dentista.",
                ]

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test",
                    model="test-model",
                    content=self.responses.pop(0),
                )

        provider = ResponseProvider()
        inputs = iter([
            "/event add 2026-12-03T10:00:00-04:00 | Cita en el dentista",
            "¿Qué eventos tengo la próxima semana?",
            "¿Qué eventos tengo la próxima semana?",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {
                "ATLAS_MODE": "",
                "ATLAS_TIMEZONE": "America/Santo_Domingo",
            }):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )

        self.assertEqual(len(provider.requests), 4)
        natural_response = next(item for item in output if "La próxima semana tienes una cita" in item)
        repeated_response = next(item for item in output if "¡Sí, ya te lo había comentado!" in item)
        self.assertNotIn("+00:00", natural_response)
        self.assertNotIn("ID:", natural_response)
        self.assertNotIn("+00:00", repeated_response)
        self.assertNotIn("ID:", repeated_response)
        repeated_messages = provider.requests[3].messages
        self.assertTrue(any(
            message.role.value == "user"
            and "¿Qué eventos tengo la próxima semana?" in message.content
            for message in repeated_messages
        ))
        self.assertTrue(any(
            message.role.value == "assistant"
            and "La próxima semana tienes una cita" in message.content
            for message in repeated_messages
        ))

    def test_main_resolves_weekly_follow_up_from_persisted_history_after_restart(self):
        class ResponseProvider:
            def __init__(self, *contents):
                self.contents = list(contents)
                self.requests = []

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test", model="test-model", content=self.contents.pop(0),
                )

        first_provider = ResponseProvider(
            "{\"protocol\":\"atlas-retrieval-plan/1\",\"outcome\":\"retrieve\",\"requests\":[{\"capability\":\"events.search\",\"arguments\":{\"time_range\":{\"kind\":\"relative_expression\",\"text\":\"la próxima semana\"},\"limit\":20}}],\"clarification\":null}",
            "Tienes una cita en el dentista el jueves 3 de diciembre a las diez.",
        )
        second_provider = ResponseProvider(
            "{\"protocol\":\"atlas-retrieval-plan/1\",\"outcome\":\"retrieve\",\"requests\":[{\"capability\":\"events.search\",\"arguments\":{\"time_range\":{\"kind\":\"relative_expression\",\"text\":\"la próxima semana\"},\"limit\":20}}],\"clarification\":null}",
            "¡Sí! Ya te había contado lo de la cita del dentista: jueves a las diez.",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {
                "ATLAS_MODE": "",
                "ATLAS_TIMEZONE": "America/Santo_Domingo",
            }):
                first_inputs = iter([
                    "/event add 2026-12-03T10:00:00-04:00 | Cita en el dentista",
                    "¿Qué eventos tengo la próxima semana?",
                    "/exit",
                ])
                main(
                    input_fn=lambda _prompt: next(first_inputs),
                    output_fn=lambda _value: None,
                    user_id="test-user",
                    provider=first_provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
                second_inputs = iter(["¿Y para la próxima semana?", "/exit"])
                second_output = []
                main(
                    input_fn=lambda _prompt: next(second_inputs),
                    output_fn=second_output.append,
                    user_id="test-user",
                    provider=second_provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )

        self.assertEqual(len(first_provider.requests), 2)
        self.assertEqual(len(second_provider.requests), 2)
        self.assertTrue(any("¡Sí! Ya te había contado" in item for item in second_output))
        previous_turns = second_provider.requests[0].messages
        self.assertTrue(any(
            message.role.value == "user"
            and "¿Qué eventos tengo la próxima semana?" in message.content
            for message in previous_turns
        ))
        self.assertTrue(any(
            message.role.value == "assistant"
            and "Tienes una cita en el dentista" in message.content
            for message in previous_turns
        ))

    def test_main_creates_relative_event_using_explicit_timezone(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test",
                    model="test-model",
                    content='{"action":"create_event","title":"Dentista","starts_at":"","time_expression":"mañana a las nueve","due_at":"","location":"","clarification":"","date_expression":""}',
                )

        provider = IntentProvider()
        inputs = iter([
            "Agenda dentista mañana a las nueve",
            "sí",
            "/events",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {
                "ATLAS_MODE": "",
                "ATLAS_TIMEZONE": "America/Santo_Domingo",
            }):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
        self.assertEqual(len(provider.requests), 1)
        self.assertTrue(any("America/Santo_Domingo" in item for item in output))
        self.assertTrue(any("Evento creado" in item for item in output))
        self.assertTrue(any("Dentista" in item for item in output))

    def test_main_creates_task_with_relative_due_date_after_confirmation(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test",
                    model="test-model",
                    content='{"action":"create_task","title":"Pagar factura","starts_at":"","time_expression":"mañana","due_at":"","location":"","clarification":"","date_expression":""}',
                )

        provider = IntentProvider()
        inputs = iter([
            "Recuérdame pagar factura mañana",
            "sí",
            "/tasks",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {
                "ATLAS_MODE": "",
                "ATLAS_TIMEZONE": "America/Santo_Domingo",
            }):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
        self.assertEqual(len(provider.requests), 1)
        self.assertTrue(any("Vencimiento:" in item for item in output))
        self.assertTrue(any("Tarea creada" in item for item in output))
        self.assertTrue(any("Pagar factura" in item and "23:59" in item for item in output))

    def test_main_lists_tasks_for_relative_day_in_natural_language(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []
                self.responses = [
                    '{"action":"create_task","title":"Pagar factura","starts_at":"","time_expression":"mañana","due_at":"","location":"","clarification":"","date_expression":""}',
                    "{\"protocol\":\"atlas-retrieval-plan/1\",\"outcome\":\"retrieve\",\"requests\":[{\"capability\":\"tasks.search\",\"arguments\":{\"time_range\":{\"kind\":\"relative_expression\",\"text\":\"mañana\"},\"limit\":20}}],\"clarification\":null}",
                    "Tienes pendiente «Pagar factura», con vencimiento mañana a las 11:59 p. m.",
                ]

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test", model="test-model",
                    content=self.responses.pop(0),
                )

        provider = IntentProvider()
        inputs = iter([
            "Recuérdame pagar factura mañana",
            "sí",
            "¿Qué tareas vencen mañana?",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {
                "ATLAS_MODE": "",
                "ATLAS_TIMEZONE": "America/Santo_Domingo",
            }):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
        self.assertEqual(len(provider.requests), 3)
        self.assertTrue(any("Tarea creada" in item for item in output))
        self.assertTrue(any("Tienes pendiente" in item for item in output))
        self.assertTrue(any("Pagar factura" in item for item in output))
        self.assertIn('"tasks"', provider.requests[2].messages[-1].content)

    def test_main_completes_task_in_natural_language_only_after_confirmation(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []
                self.responses = [
                    '{"action":"create_task","title":"Comprar leche","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}',
                    '{"action":"complete_task","title":"Comprar leche","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}',
                ]

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test", model="test-model",
                    content=self.responses.pop(0),
                )

        provider = IntentProvider()
        inputs = iter([
            "Recuérdame comprar leche",
            "sí",
            "Marca la tarea Comprar leche como completada",
            "sí",
            "/tasks all",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {"ATLAS_MODE": ""}):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
        self.assertEqual(len(provider.requests), 2)
        self.assertTrue(any("Completar tarea: Comprar leche" in item for item in output))
        self.assertTrue(any("Tarea completada" in item for item in output))
        self.assertTrue(any("completed" in item and "Comprar leche" in item for item in output))

    def test_main_creates_task_from_natural_language_only_after_confirmation(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []

            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(
                    provider="test",
                    model="test-model",
                    content='{"action":"create_task","title":"Comprar leche","starts_at":"","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}',
                )

        provider = IntentProvider()
        inputs = iter([
            "Recuérdame comprar leche",
            "sí",
            "/tasks",
            "/exit",
        ])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {"ATLAS_MODE": ""}):
                main(
                    input_fn=lambda _prompt: next(inputs),
                    output_fn=output.append,
                    user_id="test-user",
                    provider=provider,
                    model="test-model",
                    conversation_db_path=database_path,
                )
        self.assertEqual(len(provider.requests), 1)
        self.assertTrue(any("¿Confirmas?" in item for item in output))
        self.assertTrue(any("Tarea creada" in item for item in output))
        self.assertTrue(any("Comprar leche" in item for item in output))



    def test_main_reschedules_event_naturally_only_after_confirmation(self):
        class IntentProvider:
            def __init__(self):
                self.requests = []
                self.responses = [
                    '{"action":"create_event","title":"Dentista","starts_at":"2026-12-01T09:00:00-04:00","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}',
                    '{"action":"reschedule_event","title":"Dentista","starts_at":"2026-12-02T10:00:00-04:00","time_expression":"","due_at":"","location":"","clarification":"","date_expression":""}',
                ]
            def generate(self, request):
                self.requests.append(request)
                return LLMResponse(provider="test", model="test-model", content=self.responses.pop(0))
        provider = IntentProvider()
        inputs = iter(["Agenda Dentista 2026-12-01T09:00:00-04:00", "sí", "Reprograma Dentista para 2026-12-02T10:00:00-04:00", "sí", "/events all", "/exit"])
        output = []
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "atlas" / "conversations.sqlite3"
            with patch.dict(os.environ, {"ATLAS_MODE": ""}):
                main(input_fn=lambda _prompt: next(inputs), output_fn=output.append, user_id="test-user", provider=provider, model="test-model", conversation_db_path=database_path)
        self.assertEqual(len(provider.requests), 2)
        self.assertTrue(any("Actual: 2026-12-01T09:00:00-04:00" in item and "Nuevo inicio: 2026-12-02T10:00:00-04:00" in item for item in output))
        self.assertTrue(any("Evento reprogramado" in item for item in output))
        self.assertTrue(any("2026-12-02T14:00:00+00:00" in item for item in output))

if __name__ == "__main__":
    unittest.main()
