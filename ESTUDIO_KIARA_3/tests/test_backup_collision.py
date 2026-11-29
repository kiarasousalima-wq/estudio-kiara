import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

from kiara3.backup import make_backup
from kiara3.core import TZ
from kiara3.storage import Store


class BackupCollisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root / "kiara.sqlite3")
        self.addCleanup(self.store.close)

    def test_same_second_backups_preserve_each_snapshot(self):
        self.enterContext(patch("kiara3.backup.uuid4", create=True,
                                side_effect=[UUID(int=n) for n in (1, 1, 2)]))
        now = datetime(2026, 11, 29, 12, 0, tzinfo=TZ)
        self.store.add_event("rio", "2026-11-29T14:20:00-03:00", "Primeira extração")
        earlier = make_backup(self.store, self.root / "backups", now=now)
        self.store.add_event("look", "2026-11-29T16:20:00-03:00", "Segunda extração")
        later = make_backup(self.store, self.root / "backups", now=now)

        self.assertNotEqual(earlier, later)
        self.assertEqual(len(list((self.root / "backups").glob("*.sqlite3"))), 2)
        for path, expected in ((earlier, 1), (later, 2)):
            with closing(sqlite3.connect(path)) as copy:
                self.assertEqual(copy.execute("SELECT count(*) FROM events").fetchone()[0], expected)
        self.assertFalse(list((self.root / "backups").glob("*.tmp")))

    def test_rotation_keeps_latest_snapshots_when_timestamp_is_identical(self):
        backups = self.root / "backups"
        self.enterContext(patch("kiara3.backup.uuid4", create=True,
                                side_effect=[UUID(int=n) for n in (3, 2, 1)]))
        now = datetime(2026, 11, 29, 12, 0, tzinfo=TZ)
        self.store.add_event("rio", "2026-11-29T14:20:00-03:00", "Primeira extração")
        first = make_backup(self.store, backups, keep=2, now=now)
        os.utime(first, ns=(100, 100))
        self.store.add_event("look", "2026-11-29T16:20:00-03:00", "Segunda extração")
        second = make_backup(self.store, backups, keep=2, now=now)
        os.utime(second, ns=(200, 200))
        self.store.add_event("rio", "2026-11-29T18:20:00-03:00", "Terceira extração")
        third = make_backup(self.store, backups, keep=2, now=now)

        self.assertEqual(set(backups.glob("*.sqlite3")), {second, third})
        self.assertFalse(first.exists())
        for path, expected in ((second, 2), (third, 3)):
            with closing(sqlite3.connect(path)) as copy:
                self.assertEqual(copy.execute("SELECT count(*) FROM events").fetchone()[0], expected)

    def test_crashed_copy_is_not_published_or_counted_during_rotation(self):
        backups = self.root / "backups"
        now = datetime(2026, 11, 29, 12, 0, tzinfo=TZ)
        self.store.add_event("rio", "2026-11-29T14:20:00-03:00", "Primeira extração")
        with patch("kiara3.backup.uuid4", return_value=UUID(int=1)):
            earlier = make_backup(self.store, backups, keep=2, now=now)
        os.utime(earlier, ns=(100, 100))
        crash = r'''
import os, sys, threading
from datetime import datetime
from types import SimpleNamespace
from uuid import UUID
sys.path.insert(0, sys.argv[2])
from kiara3 import backup
from kiara3.core import TZ
class CrashSource:
    def backup(self, output):
        os._exit(73)
backup.uuid4 = lambda: UUID(int=2)
backup.make_backup(SimpleNamespace(db=CrashSource(), lock=threading.RLock()),
                   sys.argv[1], keep=2, now=datetime(2026, 11, 29, 12, 0, tzinfo=TZ))
'''
        result = subprocess.run([sys.executable, "-c", crash, str(backups),
                                 str(Path(__file__).resolve().parents[1])],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 73, result.stdout + result.stderr)
        published_after_crash = set(backups.glob("*.sqlite3"))
        self.store.add_event("look", "2026-11-29T16:20:00-03:00", "Segunda extração")
        with patch("kiara3.backup.uuid4", side_effect=[UUID(int=2), UUID(int=3)]):
            later = make_backup(self.store, backups, keep=2, now=now)

        self.assertEqual(set(backups.glob("*.sqlite3")), {earlier, later})
        self.assertEqual(published_after_crash, {earlier})
        for path, expected in ((earlier, 1), (later, 2)):
            with closing(sqlite3.connect(path)) as copy:
                self.assertEqual(copy.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(copy.execute("SELECT count(*) FROM events").fetchone()[0], expected)

    def test_promotion_does_not_remove_a_new_reservation_for_the_same_id(self):
        self.store.add_event("rio", "2026-11-29T14:20:00-03:00", "Primeira extração")
        replace = Path.replace

        def reserve_after_promotion(source, target):
            result = replace(source, target)
            # Another process acquires the now-free temporary name before we return.
            with source.open("xb") as reservation:
                reservation.write(b"another backup reservation")
            return result

        with patch.object(Path, "replace", reserve_after_promotion):
            snapshot = make_backup(self.store, self.root / "backups")

        reservation = snapshot.with_suffix(".tmp")
        self.assertTrue(reservation.exists(), "A new reservation was deleted after promotion")
        self.assertEqual(reservation.read_bytes(), b"another backup reservation")
        with closing(sqlite3.connect(snapshot)) as copy:
            self.assertEqual(copy.execute("SELECT count(*) FROM events").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
