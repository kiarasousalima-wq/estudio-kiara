import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from kiara3.backup import make_backup
from kiara3.core import ANIMALS, TZ
from kiara3.stats import BASE, NAMES, StatsFeed
from kiara3.storage import Store


def fixture(game, age=0):
    return {"status": "externo", "scope": "geral · 1º prêmio", "unit": "dias",
            "items": [{"group": n, "name": ANIMALS[n-1], "days": 9-n} for n in range(1, 6)],
            "source": BASE + "?l=" + NAMES[game][0],
            "checked_at": (datetime.now(TZ) - timedelta(minutes=age)).isoformat(),
            "sha256": "a" * 64}


class ExternalHistoryPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "kiara.sqlite3"
        self.store = Store(self.path)
        self.addCleanup(lambda: self.store.close())

    def reopen(self):
        self.store.close()
        self.store = Store(self.path)
        return StatsFeed(self.store)

    def populate(self):
        feed = StatsFeed(self.store)
        with patch("kiara3.stats.fetch_ranking", side_effect=fixture):
            feed.refresh()
        return feed

    def test_first_start_does_not_invent_history(self):
        feed = StatsFeed(self.store)
        self.assertEqual(feed.status()["rio"]["history_storage"], "sem_historico")
        self.assertNotIn("last_valid", feed.status()["rio"])
        self.assertEqual(self.store.load_external_ranking_history("rio"), None)

    def test_restart_and_timeout_preserve_historical_only(self):
        original = self.populate().status()["rio"]
        feed = self.reopen()
        row = feed.status()["rio"]
        self.assertEqual(row["status"], "aguardando")
        self.assertEqual(row["items"], [])
        self.assertEqual(row["history_storage"], "persistido")
        self.assertEqual(row["last_valid"]["checked_at"], original["checked_at"])
        self.assertEqual(row["last_valid"]["source"], original["source"])
        self.assertEqual(row["last_valid"]["status"], "historico_externo")
        with patch("kiara3.stats.fetch_ranking", side_effect=TimeoutError("timeout")):
            feed.refresh()
        row = feed.status()["rio"]
        self.assertEqual(row["status"], "falha")
        self.assertEqual(row["items"], [])
        self.assertEqual(row["last_valid"]["items"], original["items"])
        self.assertEqual(feed.status()["look"]["last_valid"]["source"], fixture("look")["source"])
        self.assertEqual(feed.status()["federal"]["last_valid"]["source"], fixture("federal")["source"])

    def test_recovery_and_expiry_keep_original_timestamp(self):
        feed = self.populate()
        previous = feed.status()["rio"]["checked_at"]
        fresh = fixture("rio")
        with patch("kiara3.stats.fetch_ranking", side_effect=lambda g: fresh if g == "rio" else fixture(g)):
            feed.refresh()
        self.assertEqual(self.store.load_external_ranking_history("rio")["checked_at"], fresh["checked_at"])
        old = fixture("rio", 16)
        with patch("kiara3.stats.fetch_ranking", side_effect=lambda g: old if g == "rio" else fixture(g)):
            feed.refresh()
        self.assertEqual(feed.status()["rio"]["status"], "desatualizado")
        self.assertEqual(feed.status()["rio"]["items"], [])
        self.assertEqual(self.reopen().status()["rio"]["last_valid"]["checked_at"], old["checked_at"])

    def test_corruption_isolated_and_healed_by_new_valid_reading(self):
        self.populate()
        with self.store.lock, self.store.db:
            self.store.db.execute("UPDATE settings SET value=? WHERE key=?",
                                  ("{invalid", "external_ranking_history_v1:rio"))
        feed = self.reopen()
        self.assertEqual(feed.status()["rio"]["history_storage"], "indisponivel")
        self.assertNotIn("last_valid", feed.status()["rio"])
        self.assertEqual(feed.status()["look"]["history_storage"], "persistido")
        with patch("kiara3.stats.fetch_ranking", side_effect=fixture):
            feed.refresh()
        self.assertEqual(feed.status()["rio"]["history_storage"], "persistido")
        self.assertEqual(self.reopen().status()["rio"]["last_valid"]["status"], "historico_externo")

    def test_untrusted_snapshot_is_not_restored(self):
        variants = []
        for update in ({"source": fixture("look")["source"]},
                       {"checked_at": (datetime.now(TZ) + timedelta(days=1)).isoformat()},
                       {"checked_at": "2026-11-28T12:00:00"},
                       {"sha256": "bad"}, {"items": []}):
            variants.append({**fixture("rio"), **update})
        duplicate = fixture("rio")
        duplicate["items"][1] = dict(duplicate["items"][0])
        variants.append(duplicate)
        for invalid in variants:
            with self.subTest(invalid=invalid):
                self.store.save_external_ranking_history("rio", invalid)
                feed = StatsFeed(self.store)
                self.assertNotIn("last_valid", feed.status()["rio"])
                self.assertEqual(feed.status()["rio"]["history_storage"], "indisponivel")

    def test_write_failure_keeps_memory_and_does_not_claim_persistence(self):
        self.populate()
        prior = self.store.load_external_ranking_history("rio")
        feed = StatsFeed(self.store)
        with patch.object(self.store, "save_external_ranking_history", side_effect=sqlite3.OperationalError("readonly")), \
                patch("kiara3.stats.fetch_ranking", side_effect=fixture):
            feed.refresh()
        self.assertEqual(feed.status()["rio"]["status"], "externo")
        self.assertEqual(feed.status()["rio"]["history_storage"], "somente_memoria")
        self.assertEqual(self.store.load_external_ranking_history("rio"), prior)

    def test_backup_contains_cache_and_preserves_operation_flags(self):
        self.store.set_setting("hold", True)
        self.store.set_setting("publishing", False)
        self.populate()
        saved = self.store.load_external_ranking_history("rio")
        backup = make_backup(self.store, Path(self.tmp.name) / "backup")
        restored = Store(backup)
        try:
            self.assertTrue(restored.setting("hold"))
            self.assertFalse(restored.setting("publishing"))
            self.assertEqual(restored.load_external_ranking_history("rio"), saved)
            self.assertEqual(StatsFeed(restored).status()["rio"]["items"], [])
            self.assertEqual(restored.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            restored.close()
