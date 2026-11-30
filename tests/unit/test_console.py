"""Pruebas del contrato de presentación de respuestas en consola."""

import unittest
from types import SimpleNamespace

from atlas.adapters.console import run_console
from atlas.assistant.models import AssistantResponseKind


class ConsoleResponsePresentationTests(unittest.TestCase):
    def test_command_handler_response_gets_common_prefix(self):
        output = []
        runtime = SimpleNamespace(respond=lambda _content: self.fail("runtime no debe ejecutarse"))
        inputs = iter(["/remember algo", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=lambda _value: None,
            command_handler=lambda _content: "Recuerdo guardado.",
        )

        self.assertIn("Atlas> Recuerdo guardado.", output)

    def test_command_handler_does_not_duplicate_existing_prefix(self):
        output = []
        runtime = SimpleNamespace(respond=lambda _content: self.fail("runtime no debe ejecutarse"))
        inputs = iter(["/command", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=lambda _value: None,
            command_handler=lambda _content: "Atlas> Operación completada.",
        )

        self.assertIn("Atlas> Operación completada.", output)
        self.assertNotIn("Atlas> Atlas> Operación completada.", output)

    def test_non_streaming_runtime_response_gets_common_prefix(self):
        output = []
        runtime = SimpleNamespace(
            respond=lambda _content: SimpleNamespace(
                kind=AssistantResponseKind.RESULT,
                content="Respuesta normal.",
            ),
        )
        inputs = iter(["hola", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=lambda _value: None,
        )

        self.assertIn("Atlas> Respuesta normal.", output)

    def test_streaming_response_keeps_single_prefix_and_streams_tokens(self):
        output = []
        written = []

        def respond_streaming(_content, on_token):
            on_token("Hola ")
            on_token("mundo.")
            return SimpleNamespace(kind=AssistantResponseKind.RESULT, content="Hola mundo.")

        runtime = SimpleNamespace(respond_streaming=respond_streaming)
        inputs = iter(["hola", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=written.append,
        )

        self.assertEqual("".join(written), "Atlas> Hola mundo.\n")
        self.assertEqual(sum(part == "Atlas> " for part in written), 1)

    def test_streaming_error_without_tokens_uses_initial_prefix(self):
        output = []
        written = []
        runtime = SimpleNamespace(
            respond_streaming=lambda _content, _on_token: SimpleNamespace(
                kind=AssistantResponseKind.ERROR,
                content="No se pudo completar la solicitud.",
            ),
        )
        inputs = iter(["hola", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=written.append,
        )

        self.assertEqual("".join(written), "Atlas> No se pudo completar la solicitud.\n")

    def test_streaming_error_after_partial_tokens_gets_prefixed_error_line(self):
        output = []
        written = []

        def respond_streaming(_content, on_token):
            on_token("Respuesta parcial")
            return SimpleNamespace(
                kind=AssistantResponseKind.ERROR,
                content="La generación terminó con error.",
            )

        runtime = SimpleNamespace(respond_streaming=respond_streaming)
        inputs = iter(["hola", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=written.append,
        )

        self.assertEqual(
            "".join(written),
            "Atlas> Respuesta parcial\\nAtlas> La generación terminó con error.\\n",
        )

    def test_help_and_session_messages_use_common_prefix(self):
        output = []
        runtime = SimpleNamespace(respond=lambda _content: self.fail("runtime no debe ejecutarse"))
        inputs = iter(["/help", "/exit"])

        run_console(
            runtime,
            input_fn=lambda _prompt: next(inputs),
            output_fn=output.append,
            write_fn=lambda _value: None,
        )

        self.assertTrue(output[0].startswith("Atlas> Atlas está listo."))
        self.assertTrue(output[1].startswith("Atlas> Comandos de Atlas:"))
        self.assertEqual(output[2], "Atlas> Hasta luego.")
