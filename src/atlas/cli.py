"""Punto de composición para ejecutar Atlas en una terminal local."""
import os
from pathlib import Path
from typing import Callable
from uuid import uuid4

from atlas.adapters.console import run_console
from atlas.adapters.console_conversations import ConversationConsoleCommands
from atlas.adapters.console_personal_memory import PersonalMemoryConsoleCommands
from atlas.adapters.console_operational_assistant import ConsoleOperationalAssistant
from atlas.adapters.console_operational_memory import OperationalMemoryConsoleCommands
from atlas.adapters.ollama import OllamaProvider
from atlas.adapters.ollama_assistant import OllamaResponseGenerator
from atlas.adapters.ollama_operational_intent import OllamaOperationalIntentInterpreter
from atlas.adapters.ollama_retrieval_planner import OllamaRetrievalPlanner
from atlas.adapters.operational_retrieval import build_operational_retrieval_registry
from atlas.adapters.ollama_operational_response import OllamaOperationalResponseFormatter
from atlas.adapters.relative_datetime import RelativeDateTimeResolver
from atlas.adapters.sqlite import (
    SQLiteConversationRepository, SQLiteDatabase, SQLitePersonalMemoryRepository,
    SQLiteOperationalEntryRepository, prepare_personal_memory_database_path,
)
from atlas.adapters.sqlite.conversation_backup import ConversationBackup
from atlas.adapters.sqlite.conversation_export import ConversationExport
from atlas.adapters.sqlite.conversation_storage import prepare_conversation_database_path
from atlas.adapters.system_clock import SystemClock
from atlas.core.errors import ContractError
from atlas.application import AtlasCore, ConversationContextProcessor
from atlas.application.conversation_manager import ConversationManager
from atlas.application.personal_memory_manager import PersonalMemoryManager
from atlas.application.operational_memory_manager import OperationalMemoryManager
from atlas.application.retrieval_capabilities import RetrievalPolicy
from atlas.application.retrieval_coordinator import RetrievalCoordinator
from atlas.assistant.conversation import Conversation, ConversationStatus
from atlas.assistant.local_console import LocalConsoleRequestFactory, LocalModeResponseGenerator
from atlas.assistant.service import AssistantService
from atlas.ports.llm import LLMProvider

DEFAULT_MODEL = "gemma4:e2b-it-q4_K_M"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_CONVERSATION_HISTORY_TURNS = 8
DEFAULT_CONVERSATION_MESSAGE_CHARS = 2000


def main(*, input_fn: Callable[[str], str] = input, output_fn: Callable[[str], None] = print,
         write_fn: Callable[[str], None] | None = None, user_id: str | None = None,
         provider: LLMProvider | None = None, model: str | None = None, ollama_url: str | None = None,
         conversation_db_path: str | Path | None = None,
         personal_memory_db_path: str | Path | None = None) -> None:
    """Inicia Atlas con conversación, memoria personal y agenda local."""
    clock = SystemClock()
    selected_db_path = conversation_db_path if conversation_db_path is not None else os.environ.get("ATLAS_CONVERSATION_DB")
    database_path = prepare_conversation_database_path(selected_db_path)
    database = SQLiteDatabase(database_path)
    repository = SQLiteConversationRepository(database)
    repository.initialize()
    os.chmod(database_path, 0o600)
    active = repository.get_active_conversation()
    if active is None:
        now = clock.now()
        active = Conversation(conversation_id=str(uuid4()), title="Nueva conversación",
                              status=ConversationStatus.ACTIVE, created_at=now, updated_at=now)
        repository.create(active)
        repository.set_active_conversation(active.conversation_id)

    request_factory = LocalConsoleRequestFactory(clock, user_id=user_id, conversation_id=active.conversation_id)
    manager = ConversationManager(repository, clock)
    handler = ConversationConsoleCommands(manager, request_factory, ConversationBackup(database), ConversationExport(repository))

    selected_memory_path = personal_memory_db_path
    if selected_memory_path is None:
        selected_memory_path = os.environ.get("ATLAS_PERSONAL_MEMORY_DB")
    if selected_memory_path is None:
        selected_memory_path = database_path.with_name("personal-memory.sqlite3")
    memory_path = prepare_personal_memory_database_path(selected_memory_path)
    if memory_path.resolve() == database_path.resolve():
        raise ContractError("la base de memoria personal debe ser distinta de la base de conversaciones")
    memory_database = SQLiteDatabase(memory_path)
    memory_repository = SQLitePersonalMemoryRepository(memory_database)
    memory_repository.initialize()
    memory_manager = PersonalMemoryManager(memory_repository, clock)
    memory_handler = PersonalMemoryConsoleCommands(memory_manager)
    operational_repository = SQLiteOperationalEntryRepository(memory_database)
    operational_repository.initialize()
    operational_manager = OperationalMemoryManager(operational_repository, clock)
    operational_handler = OperationalMemoryConsoleCommands(operational_manager)

    operational_assistant = None

    def handle_command(content: str) -> str | None:
        if content.startswith("/"):
            result = operational_handler.handle(content)
            if result is not None:
                return result
            result = memory_handler.handle(content)
            if result is not None:
                return result
            return handler.handle(content)
        if operational_assistant is not None:
            return operational_assistant.handle(content)
        return None

    if os.environ.get("ATLAS_MODE", "").strip().casefold() == "offline":
        generator = LocalModeResponseGenerator()
    else:
        selected_model = model if model is not None else (os.environ.get("ATLAS_MODEL") or DEFAULT_MODEL)
        selected_url = ollama_url if ollama_url is not None else os.environ.get("ATLAS_OLLAMA_URL", DEFAULT_OLLAMA_URL)
        selected_provider = provider if provider is not None else OllamaProvider(base_url=selected_url)
        intent_provider = provider if provider is not None else OllamaProvider(
            base_url=selected_url, response_format="json",
        )
        generator = OllamaResponseGenerator(provider=selected_provider, model=selected_model)
        intent_interpreter = OllamaOperationalIntentInterpreter(intent_provider, selected_model)
        timezone_name = os.environ.get("ATLAS_TIMEZONE", "").strip()
        date_resolver = (
            RelativeDateTimeResolver(clock, timezone_name) if timezone_name else None
        )
        retrieval_registry = build_operational_retrieval_registry(
            operational_manager, date_resolver,
        )
        retrieval_coordinator = RetrievalCoordinator(
            retrieval_registry,
            RetrievalPolicy({"operational.read"}),
            date_resolver=date_resolver,
        )
        retrieval_planner = OllamaRetrievalPlanner(intent_provider, selected_model)
        operational_assistant = ConsoleOperationalAssistant(
            operational_manager,
            intent_interpreter,
            date_resolver=date_resolver,
            retrieval_planner=retrieval_planner,
            retrieval_coordinator=retrieval_coordinator,
            response_formatter=OllamaOperationalResponseFormatter(
                selected_provider, selected_model,
            ),
            conversation_history_store=repository,
            conversation_id=active.conversation_id,
        )

    service = AssistantService(response_generator=generator, clock=clock)
    processor = ConversationContextProcessor(assistant=service, history_store=repository,
        max_history_turns=DEFAULT_CONVERSATION_HISTORY_TURNS,
        max_message_chars=DEFAULT_CONVERSATION_MESSAGE_CHARS, personal_memory_store=memory_manager)
    core = AtlasCore(request_factory=request_factory, assistant=processor)
    options = {"input_fn": input_fn, "output_fn": output_fn, "command_handler": handle_command}
    if write_fn is not None:
        options["write_fn"] = write_fn
    run_console(core, **options)
