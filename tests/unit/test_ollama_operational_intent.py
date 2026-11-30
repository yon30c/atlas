"""Pruebas del intérprete JSON de intenciones operativas."""
import json
import unittest

from atlas.adapters.ollama_operational_intent import OllamaOperationalIntentInterpreter
from atlas.ports.llm import LLMResponse


class FakeProvider:
    def __init__(self, content):
        self.content = content
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return LLMResponse("test", "gemma-test", self.content, "stop")


def intent_payload(**overrides):
    payload = {
        "action": "create_task",
        "title": "pagar la factura",
        "starts_at": "",
        "time_expression": "mañana",
        "due_at": "",
        "location": "",
        "clarification": "",
        "date_expression": "",
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False)


class OllamaOperationalIntentInterpreterTests(unittest.TestCase):
    def test_accepts_literal_task_title_and_relative_due_date(self):
        interpreter = OllamaOperationalIntentInterpreter(
            FakeProvider(intent_payload()), "gemma-test",
        )
        result = interpreter.interpret("agrega una tarea para mañana: pagar la factura")
        self.assertEqual(result.action, "create_task")
        self.assertEqual(result.title, "pagar la factura")
        self.assertEqual(result.time_expression, "mañana")

    def test_prompt_includes_literal_task_example_and_following_week_semantics(self):
        provider = FakeProvider(intent_payload())
        interpreter = OllamaOperationalIntentInterpreter(provider, "gemma-test")
        interpreter.interpret("agrega una tarea para mañana: pagar la factura")
        prompt = provider.requests[0].messages[0].content
        self.assertIn('"time_expression":"mañana"', prompt)
        self.assertIn("nunca calcules due_at", prompt)
        self.assertIn("la semana siguiente", prompt)
        self.assertIn("periodo posterior a la próxima semana", prompt)

    def test_invalid_fields_are_logged_without_user_or_model_content(self):
        secret = "dato privado de prueba"
        payload = intent_payload(secret=secret)
        provider = FakeProvider(payload)
        interpreter = OllamaOperationalIntentInterpreter(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_operational_intent", level="WARNING",
        ) as captured:
            result = interpreter.interpret("agrega una tarea para mañana")
        self.assertEqual(result.action, "clarification")
        self.assertIn("reason=invalid_fields", captured.output[0])
        self.assertNotIn(secret, captured.output[0])
        self.assertNotIn("agrega una tarea", captured.output[0])

    def test_nonliteral_task_date_has_safe_rejection_code(self):
        provider = FakeProvider(intent_payload(time_expression="el próximo día"))
        interpreter = OllamaOperationalIntentInterpreter(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_operational_intent", level="WARNING",
        ) as captured:
            result = interpreter.interpret("agrega una tarea para mañana: pagar la factura")
        self.assertEqual(result.action, "clarification")
        self.assertIn("reason=nonliteral_task_date", captured.output[0])
        self.assertNotIn("el próximo día", captured.output[0])


if __name__ == "__main__":
    unittest.main()
