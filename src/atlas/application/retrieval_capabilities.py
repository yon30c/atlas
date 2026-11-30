"""Registro cerrado de capacidades de recuperación controladas por Atlas."""
from dataclasses import dataclass
from types import MappingProxyType

from atlas.core.errors import AuthorizationError, ContractError


@dataclass(frozen=True, slots=True)
class CapabilityDefinition:
    capability_id: str
    permission: str
    validate_arguments: object
    execute: object
    access_mode: str = "read"

    def __post_init__(self):
        if not isinstance(self.capability_id, str) or not self.capability_id.strip():
            raise ContractError("capability_id inválido")
        if not isinstance(self.permission, str) or not self.permission.strip():
            raise ContractError("permission inválido")
        if self.access_mode != "read":
            raise ContractError("atlas-retrieval-plan/1 solo admite capacidades read")
        if not callable(self.validate_arguments) or not callable(self.execute):
            raise ContractError("la capacidad requiere validador y executor")


class CapabilityRegistry:
    """Catálogo inmutable: el modelo solo puede nombrar IDs ya registrados."""

    def __init__(self, definitions):
        definitions = tuple(definitions)
        mapping = {}
        for definition in definitions:
            if not isinstance(definition, CapabilityDefinition):
                raise ContractError("el registro contiene una definición inválida")
            if definition.capability_id in mapping:
                raise ContractError("capability_id duplicado")
            mapping[definition.capability_id] = definition
        self._definitions = MappingProxyType(mapping)

    @property
    def capability_ids(self):
        return tuple(sorted(self._definitions))

    def resolve(self, capability_id):
        try:
            return self._definitions[capability_id]
        except (KeyError, TypeError) as exc:
            raise ContractError("capacidad no registrada") from exc

    def validate(self, request):
        definition = self.resolve(request.capability)
        arguments = definition.validate_arguments(request.arguments)
        return definition, arguments


class RetrievalPolicy:
    """Política explícita read-only; no concede permisos por petición del modelo."""

    def __init__(self, allowed_permissions):
        if not isinstance(allowed_permissions, (set, frozenset, tuple)):
            raise ContractError("allowed_permissions debe ser una colección cerrada")
        self._allowed = frozenset(allowed_permissions)
        if any(not isinstance(item, str) or not item.strip() for item in self._allowed):
            raise ContractError("permiso inválido")

    def authorize(self, definition):
        if definition.permission not in self._allowed:
            raise AuthorizationError("capacidad de recuperación no autorizada")
