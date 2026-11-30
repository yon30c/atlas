"""Valida, autoriza y ejecuta planes de recuperación sin ejecución genérica."""
from dataclasses import dataclass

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
        if self.status not in {"completed", "empty", "denied", "unavailable", "failed"}:
            raise ContractError("result.status inválido")
        if not isinstance(self.records, tuple) or any(
            not isinstance(item, RetrievalRecord) for item in self.records
        ):
            raise ContractError("result.records inválido")
        if not isinstance(self.truncated, bool):
            raise ContractError("result.truncated debe ser booleano")


@dataclass(frozen=True, slots=True)
class RetrievalExecution:
    results: tuple[CapabilityResult, ...]


class RetrievalCoordinator:
    def __init__(self, registry, policy):
        if not callable(getattr(registry, "validate", None)):
            raise ContractError("registry inválido")
        if not callable(getattr(policy, "authorize", None)):
            raise ContractError("policy inválida")
        self._registry = registry
        self._policy = policy
        self._validator = IntentPlanValidator(registry, policy)

    @property
    def capability_ids(self):
        return self._registry.capability_ids

    def execute(self, plan, *, user_messages=()):
        prepared = self._validator.validate(plan, user_messages=user_messages)
        results = []
        for validated in prepared:
            definition = validated.definition
            arguments = validated.arguments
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
