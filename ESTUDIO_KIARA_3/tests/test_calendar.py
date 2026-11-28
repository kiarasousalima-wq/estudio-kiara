import tempfile
import unittest
from datetime import date
from pathlib import Path

from kiara3.calendar import expand_calendar, reference_agenda, upgrade_reference_agenda
from kiara3.storage import Store


class CalendarTests(unittest.TestCase):
    def test_rio18_upgrade_preserves_custom_agendas(self):
        old = reference_agenda()
        old["weekly"] = [r for r in old["weekly"] if not (r["game"] == "rio" and r["time"] == "18:20")]
        updated, changed = upgrade_reference_agenda({"agenda": old, "schedule_initialized": True})
        self.assertTrue(changed)
        self.assertEqual(len(updated["agenda"]["weekly"]), 14)
        custom = {"agenda": {**old, "weekly": old["weekly"][:-1]}, "schedule_initialized": True}
        untouched, changed = upgrade_reference_agenda(custom)
        self.assertFalse(changed)
        self.assertEqual(len(untouched["agenda"]["weekly"]), 12)
    def setUp(self):
        self.start = date(2026, 11, 23)  # segunda-feira
        self.config = {
            "weekly": [{"game": "rio", "label": "PT 14h20", "time": "14:20",
                        "weekdays": [0, 1, 2, 3, 4]}],
            "exceptions": [{"date": "2026-11-25", "game": "rio", "action": "skip"}],
            "extra": [{"game": "federal", "label": "Concurso especial",
                       "draw_at": "2026-11-28T20:00:00-03:00"}],
        }

    def test_weekdays_exception_and_extra(self):
        rows = expand_calendar(self.config, self.start, days=7)
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(r["game"] == "rio" for r in rows), 4)
        self.assertFalse(any(r["draw_at"].startswith("2026-11-25") for r in rows))
        self.assertEqual(len({r["id"] for r in rows}), 5)
        self.assertEqual(rows, expand_calendar(self.config, self.start, days=7))

    def test_schedule_update_cancels_old_event_but_preserves_manual_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "calendar.sqlite3")
            try:
                rows = expand_calendar(self.config, self.start, days=7)
                store.sync_calendar(rows, self.start, days=7)
                store.sync_calendar(rows, self.start, days=7)
                self.assertEqual(len(store.events(limit=None)), 5)
                removed = rows[0]
                store.sync_calendar(rows[1:], self.start, days=7)
                event = next(e for e in store.events(limit=None) if e["id"] == removed["id"])
                self.assertEqual(event["cancel_reason"], "Removida da agenda")
                store.sync_calendar(rows, self.start, days=7)
                event = next(e for e in store.events(limit=None) if e["id"] == removed["id"])
                self.assertIsNone(event["canceled_at"])
                store.set_event_canceled(removed["id"], True, "Cancelamento do operador")
                store.sync_calendar(rows, self.start, days=7)
                event = next(e for e in store.events(limit=None) if e["id"] == removed["id"])
                self.assertEqual(event["cancel_reason"], "Cancelamento do operador")
            finally:
                store.close()

    def test_invalid_day_is_rejected(self):
        self.config["weekly"][0]["weekdays"] = [7]
        with self.assertRaises(ValueError):
            expand_calendar(self.config, self.start)


if __name__ == "__main__":
    unittest.main()
