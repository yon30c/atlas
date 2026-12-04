"""Pruebas del resolvedor determinista de fechas relativas."""
from datetime import datetime, timezone
import unittest

from atlas.adapters.relative_datetime import RelativeDateTimeResolver
from atlas.core.errors import ContractError


class FixedClock:
    def __init__(self, value):
        self.value = value

    def now(self):
        return self.value


class RelativeDateTimeResolverTests(unittest.TestCase):
    def setUp(self):
        self.clock = FixedClock(datetime(2026, 11, 29, 14, 0, tzinfo=timezone.utc))
        self.resolver = RelativeDateTimeResolver(self.clock, "America/Santo_Domingo")

    def test_tomorrow_with_spanish_number_word_uses_configured_timezone(self):
        result = self.resolver.resolve("mañana a las nueve")
        self.assertEqual(result.isoformat(), "2026-11-30T09:00:00-04:00")

    def test_day_after_tomorrow_with_afternoon_time(self):
        result = self.resolver.resolve("pasado mañana a las 3 de la tarde")
        self.assertEqual(result.isoformat(), "2026-12-01T15:00:00-04:00")

    def test_midnight_and_noon_are_distinguished(self):
        midnight = self.resolver.resolve("mañana a las 12 de la noche")
        noon = self.resolver.resolve("mañana a las 12 de la tarde")
        self.assertEqual(midnight.isoformat(), "2026-11-30T00:00:00-04:00")
        self.assertEqual(noon.isoformat(), "2026-11-30T12:00:00-04:00")

    def test_tomorrow_date_range_uses_local_midnight_boundaries(self):
        start, end = self.resolver.resolve_date_range("mañana")
        self.assertEqual(start.isoformat(), "2026-11-30T00:00:00-04:00")
        self.assertEqual(end.isoformat(), "2026-12-01T00:00:00-04:00")

    def test_weekday_date_range_resolves_next_weekday(self):
        start, end = self.resolver.resolve_date_range("el viernes")
        self.assertEqual(start.isoformat(), "2026-12-04T00:00:00-04:00")
        self.assertEqual(end.isoformat(), "2026-12-05T00:00:00-04:00")

    def test_date_range_accepts_bare_weekday(self):
        start, end = self.resolver.resolve_date_range("viernes")
        self.assertEqual(start.isoformat(), "2026-12-04T00:00:00-04:00")
        self.assertEqual(end.isoformat(), "2026-12-05T00:00:00-04:00")

    def test_this_week_uses_monday_to_next_monday_local_boundaries(self):
        start, end = self.resolver.resolve_date_range("esta semana")
        self.assertEqual(start.isoformat(), "2026-11-23T00:00:00-04:00")
        self.assertEqual(end.isoformat(), "2026-11-30T00:00:00-04:00")

    def test_next_week_accepts_common_literal_variants(self):
        expected = ("2026-11-30T00:00:00-04:00", "2026-12-07T00:00:00-04:00")
        for expression in ("la próxima semana", "la proxima semana", "la semana que viene"):
            with self.subTest(expression=expression):
                start, end = self.resolver.resolve_date_range(expression)
                self.assertEqual((start.isoformat(), end.isoformat()), expected)

    def test_following_week_means_the_week_after_next_week(self):
        start, end = self.resolver.resolve_date_range("la semana siguiente")
        self.assertEqual(start.isoformat(), "2026-12-07T00:00:00-04:00")
        self.assertEqual(end.isoformat(), "2026-12-14T00:00:00-04:00")

    def test_week_range_rejects_unsupported_periods(self):
        for expression in ("este mes", "las próximas dos semanas", "esta semana a las nueve"):
            with self.subTest(expression=expression):
                with self.assertRaises(ContractError):
                    self.resolver.resolve_date_range(expression)

    def test_date_range_rejects_hour_filter(self):
        with self.assertRaises(ContractError):
            self.resolver.resolve_date_range("mañana a las nueve")

    def test_date_range_rejects_part_of_day_phrases(self):
        for expression in ("mañana por la mañana", "el viernes a las nueve", "para mañana"):
            with self.subTest(expression=expression):
                with self.assertRaises(ContractError):
                    self.resolver.resolve_date_range(expression)

    def test_date_range_rejects_multiple_days(self):
        with self.assertRaises(ContractError):
            self.resolver.resolve_date_range("hoy y mañana")

    def test_date_range_rejects_unknown_period(self):
        with self.assertRaises(ContractError):
            self.resolver.resolve_date_range("este mes")

    def test_task_due_date_without_time_defaults_to_end_of_local_day(self):
        result = self.resolver.resolve_due_date("mañana")
        self.assertEqual(result.isoformat(), "2026-11-30T23:59:00-04:00")

    def test_task_due_date_resolves_weekday_to_end_of_local_day(self):
        result = self.resolver.resolve_due_date("el viernes")
        self.assertEqual(result.isoformat(), "2026-12-04T23:59:00-04:00")

    def test_task_due_date_preserves_explicit_time(self):
        result = self.resolver.resolve_due_date("pasado mañana a las 3 de la tarde")
        self.assertEqual(result.isoformat(), "2026-12-01T15:00:00-04:00")

    def test_task_due_date_rejects_unrecognized_date(self):
        with self.assertRaises(ContractError):
            self.resolver.resolve_due_date("la próxima quincena")

    def test_weekday_resolves_to_next_occurrence(self):
        result = self.resolver.resolve("el viernes a las 9")
        self.assertEqual(result.isoformat(), "2026-12-04T09:00:00-04:00")

    def test_same_weekday_after_its_time_moves_to_following_week(self):
        result = self.resolver.resolve("el domingo a las 8")
        self.assertEqual(result.isoformat(), "2026-12-06T08:00:00-04:00")

    def test_today_in_the_past_is_rejected(self):
        with self.assertRaises(ContractError):
            self.resolver.resolve("hoy a las 8")

    def test_missing_day_or_time_is_rejected(self):
        for expression in ("mañana", "a las nueve", "el viernes por la tarde"):
            with self.subTest(expression=expression):
                with self.assertRaises(ContractError):
                    self.resolver.resolve(expression)

    def test_invalid_timezone_is_rejected(self):
        with self.assertRaises(ContractError):
            RelativeDateTimeResolver(self.clock, "Mars/Olympus")

    def test_nonexistent_dst_local_time_is_rejected(self):
        clock = FixedClock(datetime(2026, 3, 7, 12, 0, tzinfo=timezone.utc))
        resolver = RelativeDateTimeResolver(clock, "America/New_York")
        with self.assertRaises(ContractError):
            resolver.resolve("mañana a las 2:30")

    def test_ambiguous_dst_local_time_is_rejected(self):
        clock = FixedClock(datetime(2026, 10, 31, 12, 0, tzinfo=timezone.utc))
        resolver = RelativeDateTimeResolver(clock, "America/New_York")
        with self.assertRaises(ContractError):
            resolver.resolve("mañana a las 1:30")


if __name__ == "__main__":
    unittest.main()
