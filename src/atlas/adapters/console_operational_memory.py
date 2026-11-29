"""Comandos explícitos de consola para tareas y eventos personales."""
from datetime import datetime
from atlas.application.operational_memory_manager import OperationalMemoryManager
from atlas.core.errors import AtlasError, ContractError

def _parse_datetime(value: str) -> datetime:
    try: parsed=datetime.fromisoformat(value)
    except ValueError as exc: raise ContractError("fecha inválida; usa ISO-8601 con offset, por ejemplo 2026-12-01T09:00-04:00") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractError("la fecha debe incluir zona u offset, por ejemplo -04:00")
    return parsed

class OperationalMemoryConsoleCommands:
    def __init__(self, manager: OperationalMemoryManager) -> None:
        if any(not callable(getattr(manager,n,None)) for n in ("create_task","create_event","list","list_upcoming_events","complete_task","cancel_task","cancel_event","reschedule_event")):
            raise ContractError("manager operativo inválido")
        self._manager=manager

    @staticmethod
    def _format(item) -> str:
        when=item.due_at or item.starts_at
        when_text="" if when is None else f" | {when.isoformat()}"
        location="" if not item.location else f" | {item.location}"
        return f"- {item.title}{when_text}{location} | {item.status} | ID: {item.entry_id}"

    def handle(self, content: str) -> str | None:
        command,_,argument=content.strip().partition(" ")
        command,argument=command.casefold(),argument.strip()
        try:
            if command=="/task":
                action,_,rest=argument.partition(" "); action,rest=action.casefold(),rest.strip()
                if action=="add":
                    if not rest: return "Uso: /task add <título>"
                    item=self._manager.create_task(rest); return f"Tarea creada: {self._format(item)}"
                if action=="done": return f"Tarea completada: {self._manager.complete_task(rest).title}"
                if action=="cancel": return f"Tarea cancelada: {self._manager.cancel_task(rest).title}"
                return "Uso: /task add <título> | /task done <id> | /task cancel <id>"
            if command=="/tasks":
                items=self._manager.list(kind="task",status=None if argument=="all" else "open")
                return "Tareas:\n"+("\n".join(self._format(x) for x in items) if items else "No hay tareas.")
            if command=="/event":
                action,_,rest=argument.partition(" "); action,rest=action.casefold(),rest.strip()
                if action=="add":
                    parts=[x.strip() for x in rest.split("|")]
                    if len(parts)<2 or not parts[0] or not parts[1]:
                        return "Uso: /event add <inicio-ISO-8601-con-offset> | <título> | [ubicación]"
                    item=self._manager.create_event(parts[1],_parse_datetime(parts[0]),location=parts[2] if len(parts)>2 else "")
                    return f"Evento creado: {self._format(item)}"
                if action=="move":
                    entry_id,sep,date_text=rest.partition(" ")
                    if not sep or not entry_id or not date_text: return "Uso: /event move <id> <inicio-ISO-8601-con-offset>"
                    return f"Evento reprogramado: {self._format(self._manager.reschedule_event(entry_id,_parse_datetime(date_text)))}"
                if action=="cancel": return f"Evento cancelado: {self._manager.cancel_event(rest).title}"
                return "Uso: /event add <inicio-ISO-8601> | <título> | [ubicación] | /event move <id> <inicio-ISO-8601> | /event cancel <id>"
            if command=="/events":
                items=self._manager.list(kind="event",status=None) if argument=="all" else self._manager.list_upcoming_events()
                return "Eventos:\n"+("\n".join(self._format(x) for x in items) if items else "No hay eventos.")
        except (AtlasError,ValueError) as exc: return f"No se pudo ejecutar el comando: {exc}"
        return None
