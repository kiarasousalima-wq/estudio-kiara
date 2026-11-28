import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from kiara3.core import TZ, historical_results, presentation
from kiara3.storage import Store


class ScreenTests(unittest.TestCase):
    def test_screen_choice_is_independent_of_game_focus_and_persists(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            store = Store(path)
            store.set_focus_game("look")
            store.set_screen_mode("waiting")
            store.close()
            store = Store(path)
            self.assertEqual(store.focus_game(), "look")
            self.assertEqual(store.screen_mode(), "waiting")
            store.set_screen_mode("results")
            self.assertEqual(store.focus_game(), "look")
            with self.assertRaises(ValueError):
                store.set_screen_mode("invalid")
            store.close()

    def test_previous_published_result_survives_empty_today(self):
        now = datetime(2026, 11, 28, 12, 0, tzinfo=TZ)
        old = {"id": "old", "game": "rio", "label": "Rio 09h20",
               "draw_at": (now - timedelta(days=1)).isoformat(),
               "verification": {"status": "confirmado_automatico", "prizes": ["0001"] * 5},
               "publication": {"action": "encerrado"}}
        self.assertEqual(presentation([old], now, True, False)["events"], [])
        self.assertEqual(historical_results([old], True)[0]["id"], "old")
        self.assertTrue(historical_results([old], True)[0]["historical"])
        self.assertEqual(historical_results([old], False), [])

    def test_conflict_or_withdrawal_never_enters_history(self):
        base = {"draw_at": "2026-11-27T09:20:00-03:00", "publication": {"action": "publicado"},
                "verification": {"status": "confirmado_manual", "prizes": ["1234"] * 5}}
        rows = [dict(base, id="conflict", verification={"status": "conflito", "prizes": None}),
                dict(base, id="withdrawn", publication={"action": "retirado"}),
                dict(base, id="pending", publication=None)]
        self.assertEqual(historical_results(rows, True), [])


if __name__ == "__main__":
    unittest.main()
