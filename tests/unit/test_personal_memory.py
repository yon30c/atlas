"""Pruebas de memoria personal local y sus comandos de consola."""

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
import unittest

from atlas.adapters.console_personal_memory import PersonalMemoryConsoleCommands
from atlas.adapters.sqlite.database import SQLiteDatabase
from atlas.adapters.sqlite.personal_memory_repository import SQLitePersonalMemoryRepository
from atlas.adapters.sqlite.personal_memory_storage import prepare_personal_memory_database_path
from atlas.application.personal_memory_manager import PersonalMemoryManager
from atlas.core.errors import ContractError, NotFoundError


NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


class FixedClock:
    def now(self):
        return NOW


class PersonalMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_dir.name)
        self.database_path = prepare_personal_memory_database_path(
            self.directory / "personal-memory.sqlite3"
        )
        self.database = SQLiteDatabase(self.database_path)
        self.repository = SQLitePersonalMemoryRepository(self.database)
        self.repository.initialize()
        self.manager = PersonalMemoryManager(self.repository, FixedClock())
        self.commands = PersonalMemoryConsoleCommands(self.manager)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_remember_persists_and_lists_entries_across_repository_instances(self):
        saved = self.manager.remember("Prefiero respuestas breves y prácticas.")

        reopened = SQLitePersonalMemoryRepository(SQLiteDatabase(self.database_path))
        self.assertEqual(reopened.list(), (saved,))
        self.assertEqual(saved.created_at, NOW)

    def test_list_can_filter_by_text_and_respects_limit(self):
        first = self.manager.remember("El servidor se llama greed.")
        self.manager.remember("Uso Debian en el servidor.")
        self.manager.remember("Otro dato sin relación.")

        results = self.manager.list(query="servidor", limit=2)

        self.assertEqual(
            {item.content for item in results},
            {"El servidor se llama greed.", "Uso Debian en el servidor."},
        )
        self.assertEqual(len(results), 2)
        self.assertNotIn(first.memory_id, {item.memory_id for item in results} if first.content != "El servidor se llama greed." else set())

    def test_forget_removes_only_the_requested_entry(self):
        removed = self.manager.remember("Recuerdo que debe eliminarse.")
        kept = self.manager.remember("Recuerdo que debe conservarse.")

        self.manager.forget(removed.memory_id)

        self.assertEqual(self.manager.list(), (kept,))
        with self.assertRaises(NotFoundError):
            self.manager.forget(removed.memory_id)

    def test_repository_rejects_invalid_query_and_limit(self):
        with self.assertRaises(ContractError):
            self.manager.list(query=" ")
        with self.assertRaises(ContractError):
            self.manager.list(limit=0)
        with self.assertRaises(ContractError):
            self.manager.list(limit=True)

    def test_storage_file_is_private(self):
        mode = os.stat(self.database_path).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_storage_rejects_symlink_target(self):
        target = self.directory / "linked.sqlite3"
        target.symlink_to(self.database_path)
        with self.assertRaises(ContractError):
            prepare_personal_memory_database_path(target)

    def test_console_remember_list_and_forget_require_explicit_confirmation(self):
        saved = self.commands.handle("/remember Mi idioma preferido es español.")
        self.assertIn("Recuerdo guardado", saved)

        listed = self.commands.handle("/memories español")
        self.assertIn("Mi idioma preferido es español.", listed)

        usage = self.commands.handle(f"/forget {self.manager.list()[0].memory_id}")
        self.assertIn("CONFIRM", usage)
        self.assertEqual(len(self.manager.list()), 1)

        deleted = self.commands.handle(
            f"/forget {self.manager.list()[0].memory_id} CONFIRM"
        )
        self.assertEqual(deleted, "Recuerdo personal eliminado.")
        self.assertEqual(self.manager.list(), ())


if __name__ == "__main__":
    unittest.main()
