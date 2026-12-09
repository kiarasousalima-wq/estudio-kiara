import hashlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from kiara3.backup import make_backup, restore_backup
from kiara3.storage import Store


class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.profile = self.root / "perfil recuperado"
        self.store = self.enterContext(closing(Store(self.root / "origem" / "kiara.sqlite3")))
        self.event = self.store.add_event("rio", "2026-12-09T14:20:00-03:00", "Ensaio")
        self.store.add_observation(self.event, "fonte-teste", "manual", ["0123"] * 5)
        self.store.set_setting("publishing", True)
        self.store.set_screen_mode("results")
        self.backup = make_backup(self.store, self.root / "backups")

    def run_restore(self, source):
        return subprocess.run(
            [sys.executable, "-m", "kiara3.backup", str(source), str(self.profile)],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, timeout=15,
        )

    def test_command_recovers_database_in_emergency_and_preserves_source(self):
        checksum = hashlib.sha256(self.backup.read_bytes()).hexdigest()
        self.store.add_event("look", "2026-12-09T16:20:00-03:00", "Após a cópia")

        result = self.run_restore(self.backup)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({item.name for item in self.profile.iterdir()}, {"kiara.sqlite3"})
        with closing(Store(self.profile / "kiara.sqlite3")) as restored:
            self.assertEqual([event["id"] for event in restored.events()], [self.event])
            self.assertEqual(restored.db.execute(
                "SELECT prizes FROM observations WHERE event_id=?", (self.event,)
            ).fetchone()[0], '["0123", "0123", "0123", "0123", "0123"]')
            self.assertFalse(restored.setting("publishing"))
            self.assertTrue(restored.setting("hold"))
            self.assertEqual(restored.screen_mode(), "results")
        self.assertTrue(self.store.setting("publishing"))
        self.assertEqual(hashlib.sha256(self.backup.read_bytes()).hexdigest(), checksum)

    def test_refuses_an_existing_profile(self):
        self.profile.mkdir()
        existing = self.profile / "kiara.sqlite3"
        existing.write_bytes(b"preservar")
        result = self.run_restore(self.backup)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("destino já existe", result.stderr)
        self.assertEqual(existing.read_bytes(), b"preservar")

    def test_refuses_invalid_and_unrelated_backups_without_creating_a_profile(self):
        invalid = self.root / "truncado.sqlite3"
        invalid.write_bytes(self.backup.read_bytes()[:200])
        unrelated = self.root / "outro.sqlite3"
        with closing(sqlite3.connect(unrelated)) as db:
            db.execute("CREATE TABLE events (id INTEGER)")
        for source in (invalid, unrelated):
            with self.subTest(source=source.name):
                self.assertNotEqual(self.run_restore(source).returncode, 0)
                self.assertFalse(self.profile.exists())
        self.assertFalse(list(self.root.glob(".kiara-restauracao-*")))

    def test_refuses_invalid_foreign_keys(self):
        with closing(sqlite3.connect(self.backup)) as db, db:
            db.execute("DELETE FROM events WHERE id=?", (self.event,))
        with self.assertRaisesRegex(ValueError, "referências internas inválidas"):
            restore_backup(self.backup, self.profile)
        self.assertFalse(self.profile.exists())


if __name__ == "__main__":
    unittest.main()
