"""Comandos de consola para gestionar recuerdos personales explícitos."""

from atlas.application.personal_memory_manager import PersonalMemoryManager
from atlas.core.errors import ContractError, NotFoundError


class PersonalMemoryConsoleCommands:
    def __init__(self, manager: PersonalMemoryManager) -> None:
        required = ("remember", "list", "forget")
        if any(not callable(getattr(manager, name, None)) for name in required):
            raise ContractError("manager debe implementar PersonalMemoryManager")
        self._manager = manager

    def handle(self, content: str) -> str | None:
        command, _, argument = content.strip().partition(" ")
        command, argument = command.casefold(), argument.strip()
        try:
            if command == "/remember":
                if not argument:
                    return "Uso: /remember <recuerdo>. Solo se guardará el texto que indiques."
                entry = self._manager.remember(argument)
                return f"Recuerdo guardado: {entry.content}\nID: {entry.memory_id}"

            if command == "/memories":
                items = self._manager.list(query=argument or None)
                if not items:
                    return "No hay recuerdos personales que coincidan."
                lines = ["Recuerdos personales:"]
                for item in items:
                    lines.append(f"- {item.content} [ID: {item.memory_id}]")
                return "\n".join(lines)

            if command == "/forget":
                parts = argument.rsplit(" ", 1)
                if len(parts) != 2 or parts[1] != "CONFIRM":
                    return "Uso: /forget <memory_id> CONFIRM. Elimina ese recuerdo personal."
                self._manager.forget(parts[0])
                return "Recuerdo personal eliminado."
        except (ContractError, NotFoundError, ValueError) as exc:
            return f"No se pudo ejecutar el comando: {exc}"
        return None
