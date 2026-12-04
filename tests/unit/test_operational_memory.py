"""Pruebas del MVP de tareas y eventos personales."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from atlas.adapters.console_operational_memory import OperationalMemoryConsoleCommands
from atlas.adapters.sqlite.database import SQLiteDatabase
from atlas.adapters.sqlite.operational_entry_repository import SQLiteOperationalEntryRepository
from atlas.adapters.sqlite.personal_memory_storage import prepare_personal_memory_database_path
from atlas.application.operational_memory_manager import OperationalMemoryManager
from atlas.core.errors import ContractError, NotFoundError

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
class FixedClock:
    def now(self): return NOW

class OperationalMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = prepare_personal_memory_database_path(Path(self.temp_dir.name) / "personal-memory.sqlite3")
        self.database = SQLiteDatabase(self.path)
        self.repository = SQLiteOperationalEntryRepository(self.database)
        self.repository.initialize()
        self.manager = OperationalMemoryManager(self.repository, FixedClock())
        self.commands = OperationalMemoryConsoleCommands(self.manager)

    def tearDown(self): self.temp_dir.cleanup()

    def test_task_persists_and_can_be_completed(self):
        task = self.manager.create_task("Comprar alimentos")
        reopened = SQLiteOperationalEntryRepository(SQLiteDatabase(self.path))
        self.assertEqual(reopened.get(task.entry_id), task)
        completed = self.manager.complete_task(task.entry_id)
        self.assertEqual(completed.status, "completed")
        self.assertEqual(self.manager.list(kind="task", status="open"), ())

    def test_cancel_open_task_updates_status(self):
        task = self.manager.create_task("Cancelar suscripción")
        cancelled = self.manager.cancel_open_task(task.entry_id)
        self.assertEqual(cancelled.status, "cancelled")
        self.assertEqual(self.manager.list(kind="task", status="open"), ())

    def test_cancel_open_task_rejects_non_open_task(self):
        task = self.manager.create_task("Tarea completada")
        self.manager.complete_task(task.entry_id)
        with self.assertRaises(ContractError):
            self.manager.cancel_open_task(task.entry_id)

    def test_cancel_open_task_rejects_event(self):
        event = self.manager.create_event(
            "Reunión", datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc),
        )
        with self.assertRaises(ContractError):
            self.manager.cancel_open_task(event.entry_id)

    def test_event_persists_and_can_be_rescheduled(self):
        start = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
        event = self.manager.create_event("Cita médica", start, location="Centro")
        moved_start = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
        moved = self.manager.reschedule_event(event.entry_id, moved_start)
        self.assertEqual(moved.starts_at, moved_start)
        self.assertEqual(moved.location, "Centro")

    def test_cancelled_event_is_not_in_upcoming_events(self):
        event = self.manager.create_event("Reunión", datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc))
        self.manager.cancel(event.entry_id)
        self.assertEqual(self.manager.list_upcoming_events(), ())

    def test_list_supports_exclusive_upper_time_boundary(self):
        start = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
        end = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        inside = self.manager.create_task(
            "Dentro del día", due_at=datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc),
        )
        boundary = self.manager.create_task(
            "Al día siguiente", due_at=end,
        )
        result = self.manager.list(
            kind="task", status="open", from_at=start, until_at=end,
        )
        self.assertEqual(tuple(item.entry_id for item in result), (inside.entry_id,))
        self.assertNotIn(boundary, result)

    def test_list_filters_events_by_start_and_excludes_next_day_boundary(self):
        start = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
        end = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        inside = self.manager.create_event(
            "Dentro del día", datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc),
        )
        boundary = self.manager.create_event("Día siguiente", end)
        result = self.manager.list(
            kind="event", status="open", from_at=start, until_at=end,
        )
        self.assertEqual(tuple(item.entry_id for item in result), (inside.entry_id,))
        self.assertNotIn(boundary, result)

    def test_list_rejects_invalid_time_range(self):
        start = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        end = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
        with self.assertRaises(ContractError):
            self.manager.list(kind="task", from_at=start, until_at=end)

    def test_event_rejects_naive_datetime(self):
        with self.assertRaises(ContractError):
            self.manager.create_event("Evento", datetime(2026, 12, 2, 9, 0))

    def test_event_rejects_end_before_start(self):
        with self.assertRaises(ContractError):
            self.manager.create_event("Evento", datetime(2026, 12, 2, 10, tzinfo=timezone.utc),
                                      ends_at=datetime(2026, 12, 2, 9, tzinfo=timezone.utc))

    def test_commands_create_and_list_task_and_event(self):
        task_result = self.commands.handle("/task add Comprar pan")
        self.assertIn("Tarea creada", task_result)
        self.assertIn("Comprar pan", self.commands.handle("/tasks"))
        event_result = self.commands.handle("/event add 2026-12-02T09:00-04:00 | Dentista | Centro")
        self.assertIn("Evento creado", event_result)
        self.assertIn("Dentista", self.commands.handle("/events"))

    def test_command_rejects_datetime_without_offset(self):
        result = self.commands.handle("/event add 2026-12-02T09:00 | Dentista")
        self.assertIn("debe incluir zona u offset", result)

    def test_cannot_complete_an_event(self):
        event = self.manager.create_event("Reunión", datetime(2026, 12, 2, 9, tzinfo=timezone.utc))
        with self.assertRaises(ContractError):
            self.manager.complete_task(event.entry_id)

    def test_unknown_entry_is_not_found(self):
        with self.assertRaises(NotFoundError):
            self.manager.get("00000000-0000-4000-8000-000000000000")

    def test_task_command_cannot_cancel_an_event(self):
        event = self.manager.create_event("Reunión", datetime(2026, 12, 2, 9, tzinfo=timezone.utc))
        with self.assertRaises(ContractError):
            self.manager.cancel_task(event.entry_id)

    def test_event_command_cannot_cancel_a_task(self):
        task = self.manager.create_task("Pendiente")
        with self.assertRaises(ContractError):
            self.manager.cancel_event(task.entry_id)

if __name__ == "__main__": unittest.main()
