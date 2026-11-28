import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from kiara3.calendar import expand_calendar
from kiara3.core import ANIMALS, TZ, on_air
from kiara3.stats import parse_ranking
from kiara3.storage import Store


class LiveOperationTests(unittest.TestCase):
    def test_default_agenda_materializes_rio_and_look_without_typing(self):
        config = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text("utf-8"))
        rows = expand_calendar(config["agenda"], datetime(2026, 11, 26, tzinfo=TZ).date(), days=1)
        self.assertEqual(sum(row["game"] == "rio" for row in rows), 6)
        self.assertEqual(sum(row["game"] == "look" for row in rows), 8)
        self.assertEqual(len({row["id"] for row in rows}), 14)

    def test_minute_alternation_and_persistent_manual_focus(self):
        now = datetime(2026, 11, 26, 9, 20, tzinfo=TZ)
        presented = {"events": [{"game": game, "draw_at": now.isoformat()} for game in ("rio", "look")]}
        first = on_air(presented, now)
        second = on_air(presented, now + timedelta(minutes=1))
        self.assertNotEqual(first["game"], second["game"])
        self.assertEqual(on_air(presented, now + timedelta(minutes=1), "rio")["game"], "rio")
        waiting = second["game"]
        newly_confirmed = "rio" if waiting == "look" else "look"
        presented["events"] = [{**e, "display": "resultado" if e["game"] == newly_confirmed else "aguardando",
                                "publication": {"at": (now + timedelta(minutes=1)).isoformat()}
                                if e["game"] == newly_confirmed else None}
                               for e in presented["events"]]
        self.assertEqual(on_air(presented, now + timedelta(minutes=1, seconds=1))["game"], newly_confirmed)
        self.assertEqual(on_air(presented, now + timedelta(minutes=1, seconds=16))["game"], waiting)
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "kiara.sqlite3")
            try:
                store.set_focus_game("look")
            finally:
                store.close()
            store = Store(Path(tmp) / "kiara.sqlite3")
            try:
                self.assertEqual(store.focus_game(), "look")
                store.set_focus_game("auto")
                self.assertEqual(store.focus_game(), "auto")
            finally:
                store.close()

    def test_external_delay_requires_full_general_ranking(self):
        rows = "".join(f"<tr><td>{n}º {group:02d} - <b>{ANIMALS[group-1]}</b> atrasado há <b>{26-n} dias</b></td></tr>"
                       for n, group in enumerate(range(1, 26), 1))
        html = "OS GRUPOS MAIS ATRASADOS PT Rio de Janeiro 1º Prêmio no Geral<table>" + rows + "</table>"
        self.assertEqual([i["days"] for i in parse_ranking(html, "rio")], [25, 24, 23, 22, 21])
        with self.assertRaises(ValueError):
            parse_ranking(html.replace("1º Prêmio no Geral", "Horário específico"), "rio")
        with self.assertRaises(ValueError):
            parse_ranking(html.replace("PT Rio de Janeiro", "Look Goiás"), "rio")


if __name__ == "__main__":
    unittest.main()
