"""Valida planes declarativos contra el registro, la política y la procedencia."""
from dataclasses import dataclass

from atlas.core.errors import ContractError
from atlas.personal_memory.retrieval_plans import RetrievalPlan


@dataclass(frozen=True, slots=True)
class ValidatedCapabilityRequest:
    definition: object
    arguments: dict


class IntentPlanValidator:
    """Frontera de confianza: un plan no validado nunca llega a un executor."""

    def __init__(self, registry, policy):
        if not callable(getattr(registry, "validate", None)):
            raise ContractError("registry inválido")
        if not callable(getattr(policy, "authorize", None)):
            raise ContractError("policy inválida")
        self._registry = registry
        self._policy = policy

    def validate(self, plan, *, user_messages=()):
        if not isinstance(plan, RetrievalPlan) or plan.outcome != "retrieve":
            raise ContractError("solo se validan planes retrieve")
        if not isinstance(user_messages, (tuple, list)) or any(
            not isinstance(item, str) for item in user_messages
        ):
            raise ContractError("user_messages debe ser una colección de textos")
        sources = tuple(item.casefold() for item in user_messages)
        prepared = []
        requested_budget = 0
        seen_capabilities = set()
        for request in plan.requests:
            if request.capability in seen_capabilities:
                raise ContractError("una capacidad no puede repetirse dentro del mismo plan")
            seen_capabilities.add(request.capability)
            definition, arguments = self._registry.validate(request)
            self._policy.authorize(definition)
            if not isinstance(arguments, dict):
                raise ContractError("el validador de capacidad no devolvió argumentos normalizados")
            time_range = arguments.get("time_range")
            if time_range is not None:
                if not isinstance(time_range, str) or not time_range.strip():
                    raise ContractError("time_range normalizado debe ser texto no vacío")
                if not any(time_range.casefold() in source for source in sources):
                    raise ContractError("la expresión temporal no procede del usuario ni de su historial")
            limit = arguments.get("limit", 20)
            if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
                raise ContractError("el límite normalizado debe estar entre 1 y 20")
            requested_budget += limit
            prepared.append(ValidatedCapabilityRequest(definition, arguments))
        if len(prepared) > 1:
            time_ranges = tuple(item.arguments.get("time_range") for item in prepared)
            if any(value != time_ranges[0] for value in time_ranges[1:]):
                raise ContractError("un plan multi-fuente debe compartir el mismo intervalo temporal")
        if len(prepared) > 8 or requested_budget > 50:
            raise ContractError("presupuesto de solicitudes o resultados excedido")
        return tuple(prepared)
