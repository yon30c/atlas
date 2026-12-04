"""Valida, autoriza y ejecuta planes de recuperación sin ejecución genérica."""
from dataclasses import dataclass
from datetime import datetime

from atlas.core.errors import ContractError
from atlas.application.intent_plan_validator import IntentPlanValidator


@dataclass(frozen=True, slots=True)
class RetrievalRecord:
    title: str
    when: str
    location: str = ""

    def __post_init__(self):
        if not isinstance(self.title, str) or not self.title.strip():
            raise ContractError("record.title debe ser texto no vacío")
        if not isinstance(self.when, str) or not isinstance(self.location, str):
            raise ContractError("record.when y record.location deben ser texto")


@dataclass(frozen=True, slots=True)
class CapabilityResult:
    capability: str
    status: str
    records: tuple[RetrievalRecord, ...]
    truncated: bool = False
    provenance: str = "local-operational-memory"

    def __post_init__(self):
        if not isinstance(self.capability, str) or not self.capability.strip():
            raise ContractError("result.capability inválido")
        if not isinstance(self.status, str) or self.status not in {"completed", "empty", "denied", "unavailable", "failed"}:
            raise ContractError("result.status inválido")
        if not isinstance(self.records, tuple) or any(
            not isinstance(item, RetrievalRecord) for item in self.records
        ):
            raise ContractError("result.records inválido")
        if not isinstance(self.truncated, bool):
            raise ContractError("result.truncated debe ser booleano")
        if not isinstance(self.provenance, str) or not self.provenance.strip():
            raise ContractError("result.provenance debe ser texto no vacío")


@dataclass(frozen=True, slots=True)
class RetrievalExecution:
    results: tuple[CapabilityResult, ...]

    def __post_init__(self):
        if not isinstance(self.results, tuple) or any(
            not isinstance(item, CapabilityResult) for item in self.results
        ):
            raise ContractError("execution.results inválido")


class RetrievalCoordinator:
    def __init__(self, registry, policy, date_resolver=None):
        if not callable(getattr(registry, "validate", None)):
            raise ContractError("registry inválido")
        if not callable(getattr(policy, "authorize", None)):
            raise ContractError("policy inválida")
        if date_resolver is not None and not callable(
            getattr(date_resolver, "resolve_date_range", None)
        ):
            raise ContractError("date_resolver debe implementar resolve_date_range(expression)")
        self._registry = registry
        self._policy = policy
        self._validator = IntentPlanValidator(registry, policy)
        self._date_resolver = date_resolver

    @property
    def capability_ids(self):
        return self._registry.capability_ids

    def execute(self, plan, *, user_messages=()):
        prepared = self._validator.validate(plan, user_messages=user_messages)
        # Resolve each literal expression once per plan, then share the exact
        # interval across every capability that requested it.
        resolved_ranges = {}
        for validated in prepared:
            expression = validated.arguments.get("time_range")
            if expression is None or expression in resolved_ranges:
                continue
            if self._date_resolver is None:
                raise ContractError("se requiere resolver temporal Atlas para este plan")
            interval = self._date_resolver.resolve_date_range(expression)
            if (
                not isinstance(interval, tuple) or len(interval) != 2
                or any(not isinstance(value, datetime) or value.tzinfo is None
                       or value.utcoffset() is None for value in interval)
                or interval[1] <= interval[0]
            ):
                raise ContractError("Atlas devolvió un intervalo temporal inválido")
            resolved_ranges[expression] = interval
        results = []
        for validated in prepared:
            definition = validated.definition
            arguments = dict(validated.arguments)
            expression = arguments.get("time_range")
            if expression is not None:
                arguments["resolved_range"] = resolved_ranges[expression]
            records, truncated = definition.execute(arguments)
            if not isinstance(records, tuple) or any(
                not isinstance(item, RetrievalRecord) for item in records
            ):
                raise ContractError("executor devolvió registros fuera del contrato")
            if len(records) > min(20, arguments.get("limit", 20)):
                raise ContractError("executor superó el límite de resultados solicitado")
            results.append(CapabilityResult(
                capability=definition.capability_id,
                status="completed" if records else "empty",
                records=records,
                truncated=bool(truncated),
            ))
        return RetrievalExecution(tuple(results))
