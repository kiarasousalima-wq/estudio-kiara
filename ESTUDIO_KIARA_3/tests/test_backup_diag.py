import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
from pathlib import Path

import DIAGNOSTICO_KIARA_3 as diag
from kiara3.backup import make_backup
from kiara3.core import TZ
from kiara3.storage import Store


class BackupTests(unittest.TestCase):
    def test_backup_is_consistent_and_rotates(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "kiara.sqlite3")
            store.add_event("rio", "2026-11-27T14:20:00-03:00", "Rio 14:20")
            base = datetime(2026, 11, 27, 12, 0, tzinfo=TZ)
            files = [make_backup(store, Path(tmp) / "b", keep=3, now=base + timedelta(hours=i)) for i in range(5)]
            kept = sorted((Path(tmp) / "b").glob("kiara-*.sqlite3"))
            self.assertEqual(len(kept), 3)
            self.assertEqual(kept[-1], files[-1])
            con = sqlite3.connect(kept[-1])
            self.assertEqual(con.execute("select count(*) from events").fetchone()[0], 1)
            con.close()
            self.assertFalse(list((Path(tmp) / "b").glob("*.tmp")))
            store.close()

    def test_keep_must_be_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "k.sqlite3")
            with self.assertRaises(ValueError):
                make_backup(store, Path(tmp) / "b", keep=0)
            store.close()


class DiagnosticTests(unittest.TestCase):
    def test_offline_diagnostic_passes_on_clean_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Public CI excludes personal artwork; make this a presence-only fixture.
            asset_root = Path(tmp) / 'program' / 'kiara3/static/assets'
            asset_root.mkdir(parents=True)
            for name in diag.ANIMAL_IMAGES + ('kiara_espera',):
                (asset_root / (name + '.png')).write_bytes(b'fixture-presence-only')
            with patch.object(diag, 'ROOT', Path(tmp) / 'program'):
                rows = dict(diag.run(data_dir=tmp, port=59999, network=False))
            self.assertEqual(rows["Arquivos"][0], "OK")
            self.assertEqual(rows["Dados"][0], "OK")
            self.assertEqual(rows["Python"][0], "OK")

    def test_corrupt_database_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "kiara.sqlite3").write_bytes(b"isto nao e um banco sqlite" * 50)
            self.assertEqual(diag.check_data(Path(tmp))[0], "FALHA")
            (Path(tmp) / "kiara.sqlite3").unlink()

    def test_diagnostic_closes_connection_even_on_corruption(self):
        with tempfile.TemporaryDirectory(prefix="kiara # banco ") as tmp:
            db = Path(tmp) / "kiara.sqlite3"
            db.write_bytes(b"not a database")
            fake = Mock()
            fake.execute.side_effect = sqlite3.DatabaseError("corrupt")
            with patch.object(diag.sqlite3, "connect", return_value=fake) as connect:
                self.assertEqual(diag.check_data(Path(tmp))[0], "FALHA")
            fake.close.assert_called_once()
            self.assertIn("%23", connect.call_args.args[0])
            self.assertEqual(db.read_bytes(), b"not a database")


if __name__ == "__main__":
    unittest.main()
