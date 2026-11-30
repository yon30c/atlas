"""Contrato estricto para planes declarativos de recuperación read-only."""
from dataclasses import dataclass
import json
import re

from atlas.core.errors import ContractError

PROTOCOL = "atlas-retrieval-plan/1"
MAX_PLAN_BYTES = 16 * 1024
MAX_JSON_DEPTH = 8
MAX_REQUESTS = 8


class TopLevelFieldsError(ContractError):
    """El objeto raíz omite o añade campos respecto al protocolo."""

    def __init__(self, missing=(), unknown=()):
        self.missing = tuple(sorted(missing))
        self.unknown = tuple(sorted(unknown))
        super().__init__("el plan contiene campos ausentes o desconocidos")


class UnknownRequestFieldsError(ContractError):
    """Una solicitud contiene nombres de campos fuera del contrato."""

    def __init__(self, fields):
        self.fields = tuple(sorted(fields))
        super().__init__("cada solicitud contiene campos desconocidos")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("clave JSON duplicada")
        result[key] = value
    return result


def _depth(value, current=0):
    if current > MAX_JSON_DEPTH:
        raise ContractError("el plan supera la profundidad JSON permitida")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ContractError("las claves JSON deben ser texto")
            _depth(item, current + 1)
    elif isinstance(value, list):
        for item in value:
            _depth(item, current + 1)


@dataclass(frozen=True, slots=True)
class CapabilityRequest:
    capability: str
    arguments: dict

    def __post_init__(self):
        if not isinstance(self.capability, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", self.capability):
            raise ContractError("capability debe ser un identificador válido")
        if not isinstance(self.arguments, dict) or len(self.arguments) > 16:
            raise ContractError("arguments debe ser un objeto acotado")


@dataclass(frozen=True, slots=True)
class RetrievalPlan:
    outcome: str
    requests: tuple[CapabilityRequest, ...] = ()
    clarification: dict | None = None
    protocol: str = PROTOCOL

    def __post_init__(self):
        if not isinstance(self.protocol, str) or self.protocol != PROTOCOL:
            raise ContractError("versión de plan de recuperación no admitida")
        if not isinstance(self.outcome, str) or self.outcome not in {"retrieve", "clarify", "no_retrieval"}:
            raise ContractError("outcome de recuperación no permitido")
        if not isinstance(self.requests, tuple) or any(
            not isinstance(item, CapabilityRequest) for item in self.requests
        ):
            raise ContractError("requests debe ser una tupla de solicitudes")
        if len(self.requests) > MAX_REQUESTS:
            raise ContractError("el plan supera el máximo de solicitudes")
        if self.outcome == "retrieve":
            if not self.requests or self.clarification is not None:
                raise ContractError("retrieve requiere solicitudes y no admite aclaración")
        elif self.outcome == "clarify":
            if self.requests or not isinstance(self.clarification, dict):
                raise ContractError("clarify requiere aclaración y no admite solicitudes")
            if set(self.clarification) != {"question", "missing"}:
                raise ContractError("la aclaración contiene campos no permitidos")
            question = self.clarification["question"]
            missing = self.clarification["missing"]
            if not isinstance(question, str) or not question.strip() or len(question) > 500:
                raise ContractError("question debe ser texto no vacío de hasta 500 caracteres")
            if not isinstance(missing, list) or len(missing) > 8 or any(
                not isinstance(item, str) or not item.strip() or len(item) > 80
                for item in missing
            ):
                raise ContractError("missing debe ser una lista acotada de referencias")
        elif self.requests or self.clarification is not None:
            raise ContractError("no_retrieval no admite solicitudes ni aclaración")

    @classmethod
    def from_json(cls, content: str):
        if not isinstance(content, str) or not content.strip():
            raise ContractError("el plan debe ser texto JSON no vacío")
        if len(content.encode("utf-8")) > MAX_PLAN_BYTES:
            raise ContractError("el plan supera el tamaño máximo")
        try:
            payload = json.loads(
                content, object_pairs_hook=_unique_object,
                parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
            )
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            raise ContractError("el modelo no devolvió JSON estricto válido") from exc
        _depth(payload)
        if not isinstance(payload, dict):
            raise ContractError("el plan debe ser un objeto JSON")
        expected_fields = {"protocol", "outcome", "requests", "clarification"}
        actual_fields = set(payload)
        if actual_fields != expected_fields:
            raise TopLevelFieldsError(
                missing=expected_fields - actual_fields,
                unknown=actual_fields - expected_fields,
            )
        raw_requests = payload["requests"]
        if not isinstance(raw_requests, list) or len(raw_requests) > MAX_REQUESTS:
            raise ContractError("requests debe ser una lista acotada")
        requests = []
        for raw in raw_requests:
            if not isinstance(raw, dict):
                raise ContractError("cada solicitud debe ser un objeto")
            request_fields = set(raw)
            required_fields = {"capability", "arguments"}
            if not required_fields.issubset(request_fields):
                raise ContractError("cada solicitud debe incluir capability y arguments")
            if request_fields != required_fields:
                raise UnknownRequestFieldsError(request_fields - required_fields)
            capability, arguments = raw["capability"], raw["arguments"]
            if not isinstance(capability, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", capability):
                raise ContractError("capability debe ser un identificador válido")
            if not isinstance(arguments, dict) or len(arguments) > 16:
                raise ContractError("arguments debe ser un objeto acotado")
            requests.append(CapabilityRequest(capability, arguments))
        return cls(
            protocol=payload["protocol"], outcome=payload["outcome"],
            requests=tuple(requests), clarification=payload["clarification"],
        )
