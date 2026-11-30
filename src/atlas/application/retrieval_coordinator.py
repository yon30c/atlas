"""Valida, autoriza y ejecuta planes de recuperación sin ejecución genérica."""
from dataclasses import dataclass

from atlas.core.errors import ContractError
from atlas.personal_memory.retrieval_plans import RetrievalPlan


@dataclass(frozen=True, slots=True)
class RetrievalRecord:
    title: str
    when: str
    location: str = ""


@dataclass(frozen=True, slots=True)
class CapabilityResult:
    capability: str
    status: str
    records: tuple[RetrievalRecord, ...]
    truncated: bool = False
    provenance: str = "local-operational-memory"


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

    @property
    def capability_ids(self):
        return self._registry.capability_ids

    def execute(self, plan):
        if not isinstance(plan, RetrievalPlan) or plan.outcome != "retrieve":
            raise ContractError("solo se pueden ejecutar planes retrieve válidos")
        prepared = []
        requested_budget = 0
        # Validar y autorizar todo el plan antes de ejecutar la primera fuente.
        for request in plan.requests:
            definition, arguments = self._registry.validate(request)
            self._policy.authorize(definition)
            requested_budget += arguments.get("limit", 20)
            prepared.append((definition, arguments))
        if len(prepared) > 8 or requested_budget > 50:
            raise ContractError("presupuesto de solicitudes o resultados excedido")
        results = []
        for definition, arguments in prepared:
            records, truncated = definition.execute(arguments)
            if not isinstance(records, tuple) or any(
                not isinstance(item, RetrievalRecord) for item in records
            ):
                raise ContractError("executor devolvió registros fuera del contrato")
            if len(records) > 20:
                raise ContractError("executor superó el límite de resultados")
            results.append(CapabilityResult(
                capability=definition.capability_id,
                status="completed" if records else "empty",
                records=records,
                truncated=bool(truncated),
            ))
        if sum(len(item.records) for item in results) > requested_budget:
            raise ContractError("executor devolvió más resultados de los solicitados")
        return RetrievalExecution(tuple(results))
