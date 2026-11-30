"""Capacidades read-only para consultar la memoria operacional local."""
from atlas.application.retrieval_capabilities import CapabilityDefinition, CapabilityRegistry
from atlas.application.retrieval_coordinator import RetrievalRecord
from atlas.core.errors import ContractError


def _validate_arguments(arguments):
    if not isinstance(arguments, dict) or set(arguments) - {"time_range", "limit"}:
        raise ContractError("argumentos de búsqueda no permitidos")
    limit = arguments.get("limit", 20)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
        raise ContractError("limit debe estar entre 1 y 20")
    time_range = arguments.get("time_range")
    normalized = {"limit": limit, "time_range": None}
    if time_range is not None:
        if not isinstance(time_range, dict) or set(time_range) != {"kind", "text"}:
            raise ContractError("time_range inválido")
        if time_range["kind"] != "relative_expression":
            raise ContractError("solo se admiten expresiones temporales relativas")
        text = time_range["text"]
        if not isinstance(text, str) or not text.strip() or len(text) > 100:
            raise ContractError("time_range.text debe ser una expresión literal acotada")
        normalized["time_range"] = text
    return normalized


def build_operational_retrieval_registry(manager, date_resolver):
    if not callable(getattr(manager, "list", None)) or not callable(
        getattr(manager, "list_upcoming_events", None)
    ):
        raise ContractError("manager operacional inválido")

    def execute(kind):
        def run(arguments):
            limit = arguments["limit"]
            expression = arguments["time_range"]
            if expression is not None:
                interval = arguments.get("resolved_range")
                if not isinstance(interval, tuple) or len(interval) != 2:
                    raise ContractError("Atlas debe resolver el intervalo antes de ejecutar la capacidad")
                start, end = interval
                items = manager.list(
                    kind=kind, status="open", from_at=start, until_at=end, limit=limit + 1,
                )
            elif kind == "event":
                items = manager.list_upcoming_events(limit=limit + 1)
            else:
                items = manager.list(kind="task", status="open", limit=limit + 1)
            truncated = len(items) > limit
            items = items[:limit]
            records = tuple(
                RetrievalRecord(
                    title=item.title,
                    when=(item.starts_at or item.due_at).isoformat()
                    if (item.starts_at or item.due_at) is not None else "",
                    location=item.location or "",
                )
                for item in items
            )
            return records, truncated
        return run

    return CapabilityRegistry((
        CapabilityDefinition("events.search", "operational.read", _validate_arguments, execute("event")),
        CapabilityDefinition("tasks.search", "operational.read", _validate_arguments, execute("task")),
    ))
