"""Pruebas del contrato, registro y ejecución de planes de recuperación."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from atlas.adapters.ollama import OllamaResponseError
from atlas.adapters.ollama_retrieval_planner import OllamaRetrievalPlanner
from atlas.adapters.operational_retrieval import build_operational_retrieval_registry
from atlas.adapters.console_operational_assistant import ConsoleOperationalAssistant
from atlas.assistant.models import ConversationMessage, ConversationMessageRole
from atlas.application.retrieval_capabilities import (
    CapabilityDefinition, CapabilityRegistry, RetrievalPolicy,
)
from atlas.application.retrieval_coordinator import (
    RetrievalCoordinator, RetrievalRecord,
)
from atlas.core.errors import AuthorizationError, ContractError
from atlas.personal_memory.retrieval_plans import RetrievalPlan
from atlas.personal_memory.operational_intents import OperationalIntent


def plan_payload(requests, outcome="retrieve", clarification=None):
    return json.dumps({
        "protocol": "atlas-retrieval-plan/1",
        "outcome": outcome,
        "requests": requests,
        "clarification": clarification,
    })


class FakeProvider:
    def __init__(self, content, finish_reason="stop"):
        self.content = content
        self.finish_reason = finish_reason
        self.requests = []

    def generate(self, request):
        from atlas.ports.llm import LLMResponse
        self.requests.append(request)
        return LLMResponse("test", "test-model", self.content, self.finish_reason)


class RetrievalPlanContractTests(unittest.TestCase):
    def test_accepts_multiple_read_capability_requests(self):
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {"limit": 10}},
            {"capability": "tasks.search", "arguments": {"limit": 10}},
        ]))
        self.assertEqual(plan.outcome, "retrieve")
        self.assertEqual(
            tuple(item.capability for item in plan.requests),
            ("events.search", "tasks.search"),
        )

    def test_accepts_clarification_without_executable_requests(self):
        plan = RetrievalPlan.from_json(plan_payload(
            [], outcome="clarify",
            clarification={"question": "¿Qué jueves?", "missing": ["time_range.disambiguation"]},
        ))
        self.assertEqual(plan.clarification["question"], "¿Qué jueves?")

    def test_accepts_no_retrieval(self):
        plan = RetrievalPlan.from_json(plan_payload([], outcome="no_retrieval"))
        self.assertEqual(plan.outcome, "no_retrieval")

    def test_rejects_duplicate_json_keys(self):
        content = '{"protocol":"atlas-retrieval-plan/1","protocol":"atlas-retrieval-plan/1","outcome":"no_retrieval","requests":[],"clarification":null}'
        with self.assertRaises(ContractError):
            RetrievalPlan.from_json(content)

    def test_rejects_unknown_top_level_fields(self):
        payload = json.loads(plan_payload([], outcome="no_retrieval"))
        payload["execute"] = True
        with self.assertRaises(ContractError) as caught:
            RetrievalPlan.from_json(json.dumps(payload))
        self.assertEqual(caught.exception.missing, ())
        self.assertEqual(caught.exception.unknown, ("execute",))

    def test_rejects_missing_top_level_fields(self):
        payload = json.loads(plan_payload([], outcome="no_retrieval"))
        del payload["clarification"]
        with self.assertRaises(ContractError) as caught:
            RetrievalPlan.from_json(json.dumps(payload))
        self.assertEqual(caught.exception.missing, ("clarification",))
        self.assertEqual(caught.exception.unknown, ())

    def test_rejects_non_object_top_level_payload(self):
        with self.assertRaisesRegex(ContractError, "debe ser un objeto JSON"):
            RetrievalPlan.from_json("[]")

    def test_rejects_request_item_that_is_not_an_object(self):
        with self.assertRaisesRegex(ContractError, "cada solicitud debe ser un objeto"):
            RetrievalPlan.from_json(plan_payload(["events.search"]))

    def test_rejects_request_with_missing_fields(self):
        with self.assertRaisesRegex(ContractError, "debe incluir capability y arguments"):
            RetrievalPlan.from_json(plan_payload([
                {"capability": "events.search"},
            ]))

    def test_rejects_request_with_unknown_fields(self):
        with self.assertRaisesRegex(ContractError, "contiene campos desconocidos"):
            RetrievalPlan.from_json(plan_payload([
                {"capability": "events.search", "arguments": {}, "query": "events"},
            ]))

    def test_rejects_write_capability_only_at_registry_boundary(self):
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "tasks.delete", "arguments": {}},
        ]))
        registry = CapabilityRegistry(())
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        with self.assertRaises(ContractError):
            coordinator.execute(plan)

    def test_rejects_incoherent_outcome(self):
        with self.assertRaises(ContractError):
            RetrievalPlan.from_json(plan_payload([
                {"capability": "events.search", "arguments": {}},
            ], outcome="clarify",
               clarification={"question": "¿Qué día?", "missing": []}))

    def test_rejects_too_many_requests(self):
        requests = [
            {"capability": "events.search", "arguments": {}}
            for _ in range(9)
        ]
        with self.assertRaises(ContractError):
            RetrievalPlan.from_json(plan_payload(requests))


class CapabilityCoordinatorTests(unittest.TestCase):
    def test_validates_and_authorizes_every_capability_before_first_execution(self):
        calls = []
        first = CapabilityDefinition(
            "events.search", "allowed.read", lambda args: args,
            lambda args: (calls.append("events") or (), False),
        )
        second = CapabilityDefinition(
            "tasks.search", "denied.read", lambda args: args,
            lambda args: (calls.append("tasks") or (), False),
        )
        coordinator = RetrievalCoordinator(
            CapabilityRegistry((first, second)),
            RetrievalPolicy({"allowed.read"}),
        )
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {}},
            {"capability": "tasks.search", "arguments": {}},
        ]))
        with self.assertRaises(AuthorizationError):
            coordinator.execute(plan)
        self.assertEqual(calls, [])

    def test_executes_multi_source_plan_and_returns_normalized_records(self):
        def execute(title):
            return lambda _args: ((RetrievalRecord(title, "", ""),), False)
        registry = CapabilityRegistry((
            CapabilityDefinition("events.search", "operational.read", lambda args: args, execute("Dentista")),
            CapabilityDefinition("tasks.search", "operational.read", lambda args: args, execute("Factura")),
        ))
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {"limit": 10}},
            {"capability": "tasks.search", "arguments": {"limit": 10}},
        ]))
        result = coordinator.execute(plan)
        self.assertEqual(len(result.results), 2)
        self.assertEqual(result.results[0].records[0].title, "Dentista")
        self.assertEqual(result.results[1].records[0].title, "Factura")

    def test_rejects_temporal_expression_not_found_in_user_context(self):
        calls = []
        definition = CapabilityDefinition(
            "events.search", "operational.read", lambda args: {
                "limit": args.get("limit", 20),
                "time_range": args["time_range"]["text"],
            },
            lambda args: (calls.append(True) or (), False),
        )
        coordinator = RetrievalCoordinator(
            CapabilityRegistry((definition,)),
            RetrievalPolicy({"operational.read"}),
        )
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "la próxima semana"},
            }},
        ]))
        with self.assertRaises(ContractError):
            coordinator.execute(plan, user_messages=("¿Qué eventos tengo mañana?",))
        self.assertEqual(calls, [])

    def test_accepts_temporal_expression_from_previous_user_turn(self):
        calls = []
        definition = CapabilityDefinition(
            "events.search", "operational.read", lambda args: {
                "limit": args.get("limit", 20),
                "time_range": args["time_range"]["text"],
            },
            lambda args: (calls.append(args["time_range"]) or (), False),
        )
        class Resolver:
            def resolve_date_range(self, expression):
                return (
                    datetime(2026, 12, 1, tzinfo=timezone.utc),
                    datetime(2026, 12, 8, tzinfo=timezone.utc),
                )
        coordinator = RetrievalCoordinator(
            CapabilityRegistry((definition,)),
            RetrievalPolicy({"operational.read"}),
            date_resolver=Resolver(),
        )
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "la próxima semana"},
            }},
        ]))
        coordinator.execute(plan, user_messages=("¿Qué eventos tengo la próxima semana?",))
        self.assertEqual(calls, ["la próxima semana"])

    def test_rejects_write_capability_definition(self):
        with self.assertRaises(ContractError):
            CapabilityDefinition(
                "tasks.delete", "operational.write", lambda args: args,
                lambda args: ((), False), access_mode="write",
            )

    def test_shared_temporal_expression_is_resolved_once_for_both_sources(self):
        class Resolver:
            def __init__(self):
                self.calls = []

            def resolve_date_range(self, expression):
                self.calls.append(expression)
                return (
                    datetime(2026, 12, 1, tzinfo=timezone.utc),
                    datetime(2026, 12, 8, tzinfo=timezone.utc),
                )

        manager = OperationalCapabilityTests.Manager()
        resolver = Resolver()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(
            registry, RetrievalPolicy({"operational.read"}), date_resolver=resolver,
        )
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "la próxima semana"},
            }},
            {"capability": "tasks.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "la próxima semana"},
            }},
        ]))
        result = coordinator.execute(
            plan, user_messages=("¿Qué eventos y tareas tengo la próxima semana?",),
        )
        self.assertEqual(resolver.calls, ["la próxima semana"])
        self.assertEqual(manager.calls[0][2:4], manager.calls[1][2:4])
        self.assertEqual(len(result.results), 2)

    def test_rejects_different_time_ranges_in_multi_source_plan(self):
        def normalize(arguments):
            time_range = arguments.get("time_range")
            return {
                "limit": arguments.get("limit", 20),
                "time_range": None if time_range is None else time_range["text"],
            }

        registry = CapabilityRegistry((
            CapabilityDefinition("events.search", "operational.read", normalize, lambda args: ((), False)),
            CapabilityDefinition("tasks.search", "operational.read", normalize, lambda args: ((), False)),
        ))
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "esta semana"},
            }},
            {"capability": "tasks.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "la próxima semana"},
            }},
        ]))
        with self.assertRaises(ContractError):
            coordinator.execute(
                plan, user_messages=("Quiero eventos esta semana y tareas la próxima semana",),
            )

    def test_rejects_aggregate_budget_before_executor(self):
        calls = []
        definition = CapabilityDefinition(
            "events.search", "operational.read", lambda args: args,
            lambda args: (calls.append(True) or (), False),
        )
        coordinator = RetrievalCoordinator(
            CapabilityRegistry((definition,)),
            RetrievalPolicy({"operational.read"}),
        )
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {"limit": 20}},
            {"capability": "events.search", "arguments": {"limit": 20}},
            {"capability": "events.search", "arguments": {"limit": 20}},
        ]))
        with self.assertRaises(ContractError):
            coordinator.execute(plan)
        self.assertEqual(calls, [])


class OperationalCapabilityTests(unittest.TestCase):
    class Manager:
        def __init__(self):
            self.calls = []

        def list(self, *, kind=None, status=None, from_at=None, until_at=None, limit=50):
            self.calls.append((kind, status, from_at, until_at, limit))
            now = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
            item = SimpleNamespace(
                title="Dentista" if kind == "event" else "Factura",
                starts_at=now if kind == "event" else None,
                due_at=now if kind == "task" else None,
                location="Clínica" if kind == "event" else "",
            )
            return (item,)

        def list_upcoming_events(self, *, limit=50):
            return self.list(kind="event", status="open", limit=limit)

    def test_registry_exposes_only_events_and_tasks_search(self):
        registry = build_operational_retrieval_registry(self.Manager())
        self.assertEqual(registry.capability_ids, ("events.search", "tasks.search"))

    def test_rejects_unknown_arguments_and_unbounded_limits(self):
        registry = build_operational_retrieval_registry(self.Manager())
        with self.assertRaises(ContractError):
            registry.validate(SimpleNamespace(
                capability="events.search", arguments={"sql": "select *"},
            ))
        with self.assertRaises(ContractError):
            registry.validate(SimpleNamespace(
                capability="tasks.search", arguments={"limit": 100000},
            ))

    def test_searches_both_sources_without_mutation(self):
        manager = self.Manager()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {"limit": 5}},
            {"capability": "tasks.search", "arguments": {"limit": 5}},
        ]))
        result = coordinator.execute(plan)
        self.assertEqual(
            tuple(item.records[0].title for item in result.results),
            ("Dentista", "Factura"),
        )
        self.assertEqual(len(manager.calls), 2)
        self.assertTrue(all(call[1] == "open" for call in manager.calls))


class OllamaRetrievalPlannerTests(unittest.TestCase):
    def test_sends_bounded_context_and_parses_plan(self):
        response = plan_payload([
            {"capability": "events.search", "arguments": {"limit": 10}},
        ])
        provider = FakeProvider(response)
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        result = planner.plan(
            "¿Qué eventos tengo?",
            history=({"role": "user", "content": "Hola"},),
        )
        self.assertEqual(result.requests[0].capability, "events.search")
        request = provider.requests[0]
        self.assertEqual(request.temperature, 0.0)
        self.assertEqual(request.max_tokens, 512)
        self.assertIn("available_capabilities", request.messages[-1].content)

    def test_prompt_explicitly_places_limit_inside_arguments(self):
        provider = FakeProvider(plan_payload([], outcome="no_retrieval"))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        planner.plan("hola")
        system_prompt = provider.requests[0].messages[0].content
        self.assertIn("Do not include limit at the request-object level", system_prompt)
        self.assertIn("Atlas defaults limit to 20", system_prompt)
        self.assertIn("The request object has only the two keys capability and arguments", system_prompt)
        self.assertIn('"arguments":{"time_range"', system_prompt)
        self.assertIn("CONVERSATIONAL CONTINUITY IS REQUIRED", system_prompt)
        self.assertIn("keep every record category requested by the previous read", system_prompt)
        self.assertIn("keep the period from the most recent read", system_prompt)
        self.assertIn('"retrieve", "clarify", or "no_retrieval"', system_prompt)
        self.assertIn("Do not translate, rename, or modify them", system_prompt)
        self.assertNotIn('"limit":20', system_prompt)
        self.assertIn("The root object MUST always contain exactly these four keys", system_prompt)
        self.assertIn("clarification is mandatory", system_prompt)
        self.assertIn("JSON null", system_prompt)
        self.assertIn('"clarification":null', system_prompt)

    def test_invalid_json_logs_safe_rejection_code(self):
        provider = FakeProvider("esto no es JSON")
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada de la próxima semana")
        self.assertIn("reason=invalid_json", captured.output[0])
        self.assertNotIn("esto no es JSON", captured.output[0])
        self.assertNotIn("consulta privada", captured.output[0])

    def test_invalid_top_level_fields_logs_names_without_values(self):
        payload = json.loads(plan_payload([], outcome="no_retrieval"))
        payload["reasoning"] = "dato privado que no debe registrarse"
        del payload["clarification"]
        provider = FakeProvider(json.dumps(payload))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada")
        output = " ".join(captured.output)
        self.assertIn("reason=invalid_top_level_fields", output)
        self.assertIn("missing=clarification", output)
        self.assertIn("unknown=reasoning", output)
        self.assertNotIn("dato privado", output)
        self.assertNotIn("consulta privada", output)

    def test_invalid_outcome_logs_only_bounded_protocol_token(self):
        payload = json.loads(plan_payload([], outcome="retrieve_tasks"))
        provider = FakeProvider(json.dumps(payload))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada de tareas")
        output = " ".join(captured.output)
        self.assertIn("reason=invalid_outcome", output)
        self.assertIn("outcome=retrieve_tasks", output)
        self.assertNotIn("consulta privada", output)

    def test_invalid_free_text_outcome_is_not_logged(self):
        payload = json.loads(plan_payload([], outcome="retrieve my private task"))
        provider = FakeProvider(json.dumps(payload))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada")
        output = " ".join(captured.output)
        self.assertIn("outcome=<noncanonical>", output)
        self.assertNotIn("private task", output)
        self.assertNotIn("consulta privada", output)

    def test_invalid_request_shape_logs_specific_safe_reason(self):
        provider = FakeProvider(plan_payload([
            {"capability": "events.search"},
        ]))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada")
        self.assertIn("reason=request_fields_missing", captured.output[0])
        self.assertNotIn("consulta privada", captured.output[0])

    def test_unknown_request_fields_logs_only_safe_field_names(self):
        provider = FakeProvider(plan_payload([
            {"capability": "events.search", "arguments": {}, "limit": 10},
        ]))
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada")
        output = " ".join(captured.output)
        self.assertIn("reason=request_fields_unknown", output)
        self.assertIn("fields=limit", output)
        self.assertNotIn("dato privado", output)
        self.assertNotIn("consulta privada", output)

    def test_ollama_response_failure_logs_safe_reason_and_status(self):
        class FailingProvider:
            def generate(self, _request):
                raise OllamaResponseError(
                    "sensitive provider detail", reason_code="http_error", http_status=500,
                )

        planner = OllamaRetrievalPlanner(FailingProvider(), "gemma-test")
        with self.assertLogs(
            "atlas.adapters.ollama_retrieval_planner", level="WARNING",
        ) as captured:
            with self.assertRaises(ContractError):
                planner.plan("consulta privada")
        self.assertTrue(any(
            "reason=http_error http_status=500" in line for line in captured.output
        ))
        self.assertNotIn("sensitive provider detail", " ".join(captured.output))
        self.assertNotIn("consulta privada", " ".join(captured.output))

    def test_rejects_truncated_model_output(self):
        provider = FakeProvider(
            plan_payload([], outcome="no_retrieval"), finish_reason="length",
        )
        planner = OllamaRetrievalPlanner(provider, "gemma-test")
        with self.assertRaises(ContractError):
            planner.plan("¿Qué eventos tengo?")

class ConsoleRetrievalIntegrationTests(unittest.TestCase):
    class Manager:
        def __init__(self):
            self.calls = []

        def create_task(self, title, *, due_at=None):
            return SimpleNamespace(title=title, due_at=due_at, starts_at=None, location="", entry_id="task-new")

        def create_event(self, title, starts_at, *, location=""):
            return SimpleNamespace(title=title, due_at=None, starts_at=starts_at, location=location, entry_id="event-new")

        def list(self, *, kind=None, status=None, from_at=None, until_at=None, limit=50):
            self.calls.append((kind, status, from_at, until_at, limit))
            now = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
            return (SimpleNamespace(
                title="Dentista" if kind == "event" else "Factura",
                kind=kind, status="open",
                starts_at=now if kind == "event" else None,
                due_at=now if kind == "task" else None,
                location="Clínica" if kind == "event" else "",
                entry_id="entry-1",
            ),)

        def list_upcoming_events(self, *, limit=50):
            return self.list(kind="event", status="open", limit=limit)

        def complete_task(self, entry_id):
            raise AssertionError("retrieval must not mutate tasks")

        def cancel_open_task(self, entry_id):
            raise AssertionError("retrieval must not mutate tasks")

        def reschedule_event(self, entry_id, starts_at):
            raise AssertionError("retrieval must not mutate events")

    class FakeInterpreter:
        def __init__(self, intent):
            self.intent = intent
            self.calls = 0

        def interpret(self, text):
            self.calls += 1
            return self.intent

    class FakePlanner:
        def __init__(self, plan):
            self.plan_result = plan

        def plan(self, message, *, history=(), available_capabilities=()):
            return self.plan_result

    def test_combined_request_uses_planner_and_queries_both_sources(self):
        plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {"limit": 10}},
            {"capability": "tasks.search", "arguments": {"limit": 10}},
        ]))
        manager = self.Manager()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        legacy = self.FakeInterpreter(OperationalIntent("none"))
        assistant = ConsoleOperationalAssistant(
            manager, legacy, retrieval_planner=self.FakePlanner(plan),
            retrieval_coordinator=coordinator,
        )
        answer = assistant.handle("¿Qué eventos y tareas tengo?")
        self.assertIn("Dentista", answer)
        self.assertIn("Factura", answer)
        self.assertEqual(legacy.calls, 0)

    def test_kind_only_follow_up_is_planned_by_gemma_with_inherited_week(self):
        class History:
            def __init__(self):
                self.messages = []

            def get_history(self, conversation_id):
                return tuple(self.messages)

            def append_turn(self, conversation_id, user_content, assistant_content):
                self.messages.extend((
                    ConversationMessage(ConversationMessageRole.USER, user_content),
                    ConversationMessage(ConversationMessageRole.ASSISTANT, assistant_content),
                ))

        week_plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "tasks.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "esta semana"},
            }},
        ]))
        follow_up_plan = RetrievalPlan.from_json(plan_payload([
            {"capability": "events.search", "arguments": {
                "time_range": {"kind": "relative_expression", "text": "esta semana"},
            }},
        ]))

        class SequencePlanner:
            def __init__(self):
                self.results = [week_plan, follow_up_plan]
                self.calls = []

            def plan(self, message, *, history=(), available_capabilities=()):
                self.calls.append((message, tuple(history)))
                return self.results.pop(0)

        class Resolver:
            def resolve_date_range(self, expression):
                if expression != "esta semana":
                    raise AssertionError(f"unexpected period: {expression}")
                return (
                    datetime(2026, 11, 30, tzinfo=timezone.utc),
                    datetime(2026, 12, 7, tzinfo=timezone.utc),
                )

        manager = self.Manager()
        history = History()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(
            registry, RetrievalPolicy({"operational.read"}), date_resolver=Resolver(),
        )
        planner = SequencePlanner()
        legacy = self.FakeInterpreter(OperationalIntent("none"))
        assistant = ConsoleOperationalAssistant(
            manager, legacy,
            conversation_history_store=history,
            conversation_id="test-conversation",
            retrieval_planner=planner,
            retrieval_coordinator=coordinator,
        )

        assistant.handle("¿Qué tareas tienes para esta semana?")
        answer = assistant.handle("¿Y eventos?")

        self.assertIn("Dentista", answer)
        self.assertEqual(len(planner.calls), 2)
        self.assertEqual(planner.calls[1][0], "¿Y eventos?")
        self.assertTrue(any(
            item["role"] == "user"
            and item["content"] == "¿Qué tareas tienes para esta semana?"
            for item in planner.calls[1][1]
        ))
        self.assertEqual(legacy.calls, 0)
        self.assertEqual(len(manager.calls), 2)
        for kind, status, start, end, _limit in manager.calls:
            self.assertEqual(status, "open")
            self.assertEqual(start, datetime(2026, 11, 30, tzinfo=timezone.utc))
            self.assertEqual(end, datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.assertEqual(
            tuple(call[0] for call in manager.calls), ("task", "event"),
        )

    def test_combined_follow_ups_are_all_planned_by_gemma_and_keep_scope(self):
        class History:
            def __init__(self):
                self.messages = []

            def get_history(self, conversation_id):
                return tuple(self.messages)

            def append_turn(self, conversation_id, user_content, assistant_content):
                self.messages.extend((
                    ConversationMessage(ConversationMessageRole.USER, user_content),
                    ConversationMessage(ConversationMessageRole.ASSISTANT, assistant_content),
                ))

        def scoped_plan(capabilities, expression):
            return RetrievalPlan.from_json(plan_payload([
                {"capability": capability, "arguments": {
                    "time_range": {
                        "kind": "relative_expression", "text": expression,
                    },
                }}
                for capability in capabilities
            ]))

        plans = [
            scoped_plan(("events.search", "tasks.search"), "la próxima semana"),
            scoped_plan(("events.search", "tasks.search"), "la semana siguiente"),
            scoped_plan(("tasks.search",), "la semana siguiente"),
        ]

        class SequencePlanner:
            def __init__(self):
                self.results = list(plans)
                self.calls = []

            def plan(self, message, *, history=(), available_capabilities=()):
                self.calls.append((message, tuple(history)))
                return self.results.pop(0)

        class Resolver:
            timezone_name = "America/Santo_Domingo"

            def resolve(self, expression):
                raise AssertionError("resolve() no se usa")

            def resolve_due_date(self, expression):
                raise AssertionError("resolve_due_date() no se usa")

            def resolve_date_range(self, expression):
                starts = {
                    "la próxima semana": datetime(2026, 12, 7, tzinfo=timezone.utc),
                    "la semana siguiente": datetime(2026, 12, 14, tzinfo=timezone.utc),
                }
                start = starts[expression]
                return start, start + timedelta(days=7)

        manager = self.Manager()
        history = History()
        resolver = Resolver()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(
            registry, RetrievalPolicy({"operational.read"}), date_resolver=resolver,
        )
        planner = SequencePlanner()
        legacy = self.FakeInterpreter(OperationalIntent("none"))
        assistant = ConsoleOperationalAssistant(
            manager, legacy,
            date_resolver=resolver,
            conversation_history_store=history,
            conversation_id="test-conversation",
            retrieval_planner=planner,
            retrieval_coordinator=coordinator,
        )

        assistant.handle("¿Qué eventos y tareas tengo para la próxima semana?")
        assistant.handle("¿Y la semana siguiente?")
        answer = assistant.handle("¿Y tareas?")

        self.assertIn("Factura", answer)
        self.assertEqual(len(planner.calls), 3)
        self.assertEqual(
            tuple(call[0] for call in planner.calls),
            (
                "¿Qué eventos y tareas tengo para la próxima semana?",
                "¿Y la semana siguiente?",
                "¿Y tareas?",
            ),
        )
        self.assertTrue(any(
            item["role"] == "user" and item["content"] == "¿Y la semana siguiente?"
            for item in planner.calls[2][1]
        ))
        self.assertEqual(legacy.calls, 0)
        self.assertEqual(
            [(call[0], call[2], call[3]) for call in manager.calls],
            [
                ("event", datetime(2026, 12, 7, tzinfo=timezone.utc),
                 datetime(2026, 12, 14, tzinfo=timezone.utc)),
                ("task", datetime(2026, 12, 7, tzinfo=timezone.utc),
                 datetime(2026, 12, 14, tzinfo=timezone.utc)),
                ("event", datetime(2026, 12, 14, tzinfo=timezone.utc),
                 datetime(2026, 12, 21, tzinfo=timezone.utc)),
                ("task", datetime(2026, 12, 14, tzinfo=timezone.utc),
                 datetime(2026, 12, 21, tzinfo=timezone.utc)),
                ("task", datetime(2026, 12, 14, tzinfo=timezone.utc),
                 datetime(2026, 12, 21, tzinfo=timezone.utc)),
            ],
        )

    def test_planner_failure_logs_stage_and_error_type_without_user_content(self):
        class FailingPlanner:
            def plan(self, message, *, history=(), available_capabilities=()):
                raise ContractError("respuesta de plan no válida")

        manager = self.Manager()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        assistant = ConsoleOperationalAssistant(
            manager, self.FakeInterpreter(OperationalIntent("none")),
            retrieval_planner=FailingPlanner(),
            retrieval_coordinator=coordinator,
        )
        with self.assertLogs(
            "atlas.adapters.console_operational_assistant", level="WARNING",
        ) as captured:
            answer = assistant.handle("¿Qué eventos y tareas tengo para la próxima semana?")
        self.assertIn("No pude validar o ejecutar la consulta", answer)
        self.assertIn("stage=planner", captured.output[0])
        self.assertIn("error_type=ContractError", captured.output[0])
        self.assertNotIn("próxima semana", captured.output[0])
        self.assertEqual(manager.calls, [])

    def test_write_request_falls_through_to_separate_legacy_confirmation_flow(self):
        plan = RetrievalPlan.from_json(plan_payload([], outcome="no_retrieval"))
        manager = self.Manager()
        registry = build_operational_retrieval_registry(manager)
        coordinator = RetrievalCoordinator(registry, RetrievalPolicy({"operational.read"}))
        legacy = self.FakeInterpreter(OperationalIntent("create_task", title="Pagar factura"))
        assistant = ConsoleOperationalAssistant(
            manager, legacy, retrieval_planner=self.FakePlanner(plan),
            retrieval_coordinator=coordinator,
        )
        answer = assistant.handle("Recuérdame pagar factura")
        self.assertIn("¿Confirmas?", answer)
        self.assertEqual(legacy.calls, 1)


if __name__ == "__main__":
    unittest.main()
