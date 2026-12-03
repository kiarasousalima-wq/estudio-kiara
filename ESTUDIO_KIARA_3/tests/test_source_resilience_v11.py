import builtins
import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from kiara3.core import TZ
from kiara3.sources import Poller
from kiara3.stats import StatsFeed
from DIAGNOSTICO_KIARA_3 import check_obs_library


def snapshot(game, age=0):
    return {"status": "externo", "scope": "geral · 1º prêmio", "unit": "dias",
            "items": [{"group": n, "name": str(n), "days": 6-n} for n in range(1, 6)],
            "source": "https://example.invalid/" + game,
            "checked_at": (datetime.now(TZ) - timedelta(minutes=age)).isoformat(),
            "sha256": "a" * 64}


class SourceResilienceTests(unittest.TestCase):
    def test_obs_dependency_actual_import(self):
        self.assertEqual(check_obs_library()[0], "OK")

    def test_obs_dependency_missing(self):
        original = builtins.__import__
        def importer(name, *args, **kwargs):
            if name == "websockets.sync.client":
                raise ImportError(name)
            return original(name, *args, **kwargs)
        with patch("builtins.__import__", side_effect=importer):
            status, detail = check_obs_library()
        self.assertEqual(status, "AVISO")
        self.assertIn("websockets", detail)

    def test_failure_retains_history_without_current_values(self):
        feed = StatsFeed()
        with patch("kiara3.stats.fetch_ranking", side_effect=snapshot):
            feed.refresh()
        original = feed.status()["rio"]
        def fail_rio(game):
            if game == "rio":
                raise TimeoutError("timeout")
            return snapshot(game)
        with patch("kiara3.stats.fetch_ranking", side_effect=fail_rio):
            feed.refresh()
        state = feed.status()
        self.assertEqual(state["rio"]["status"], "falha")
        self.assertEqual(state["rio"]["items"], [])
        self.assertEqual(state["rio"]["last_valid"], {**original, "status": "historico_externo"})
        self.assertEqual(state["look"]["status"], "externo")
        state["rio"]["last_valid"]["items"].clear()
        self.assertEqual(len(feed.status()["rio"]["last_valid"]["items"]), 5)
        with patch("kiara3.stats.fetch_ranking", side_effect=snapshot):
            feed.refresh()
        self.assertEqual(feed.status()["rio"]["status"], "externo")
        self.assertNotIn("last_valid", feed.status()["rio"])

    def test_expiry_and_no_history_before_first_success(self):
        feed = StatsFeed()
        with patch("kiara3.stats.fetch_ranking", side_effect=TimeoutError("timeout")):
            feed.refresh()
        self.assertNotIn("last_valid", feed.status()["rio"])
        with patch("kiara3.stats.fetch_ranking", side_effect=lambda g: snapshot(g, 16)):
            feed.refresh()
        row = feed.status()["rio"]
        self.assertEqual(row["status"], "desatualizado")
        self.assertEqual(row["items"], [])
        self.assertEqual(row["last_valid"]["status"], "historico_externo")
        self.assertEqual(len(row["last_valid"]["items"]), 5)

    def test_last_success_is_per_source_and_event(self):
        store = Mock()
        poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                {"id": "bicholoterias", "type": "bicholoterias"}])
        now = datetime.now(TZ)
        poller._set_health("bichocerto", "old", "ok", now)
        poller._set_health("bichocerto", "old", "falha", now + timedelta(seconds=8), "timeout")
        poller._set_health("bichocerto", "new", "falha", now + timedelta(seconds=8), "timeout")
        poller._set_health("bicholoterias", "old", "ok", now + timedelta(seconds=8))
        events = poller.status()["bichocerto"]["events"]
        self.assertEqual(events["old"]["last_ok_at"], now.isoformat())
        self.assertNotIn("last_ok_at", events["new"])
        self.assertEqual(poller.status()["bicholoterias"]["status"], "ok")
        poller._set_health("bichocerto", "old", "ok", now + timedelta(seconds=16))
        self.assertEqual(poller.status()["bichocerto"]["events"]["old"]["last_ok_at"],
                         (now + timedelta(seconds=16)).isoformat())
