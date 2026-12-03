import json
import tempfile
import unittest
from pathlib import Path
from kiara3.core import ANIMAL_IMAGES
from kiara3.storage import Store
from MIGRAR_DADOS_V13 import migrate

class MigrationTests(unittest.TestCase):
    def fixture(self,root):
        a,b=root/"old",root/"new"
        a.mkdir();b.mkdir()
        (a/"VERSAO3.json").write_text(json.dumps({"product":"estudio-kiara-3","sequence":12}),encoding="utf-8")
        (b/"IDENTIDADE_V13.json").write_text(json.dumps({"release":"KIARA-PC-V13"}),encoding="utf-8")
        for p in (a,b):(p/"config.json").write_text(json.dumps({"agenda":{"weekly":[]},"obs":{"scene_map":{}}}),encoding="utf-8")
        (a/"dados").mkdir()
        s=Store(a/"dados/kiara.sqlite3")
        try:s.set_setting("hold",False)
        finally:s.close()
        assets=a/"kiara3/static/assets";assets.mkdir(parents=True)
        for name in (*ANIMAL_IMAGES,"kiara_espera"):(assets/(name+".png")).write_bytes(b"fixture")
        for rel in ("old.bat","dados/obs_password.dpapi","dados/mobile_operacional_v1/identity.json","ambiente_python/old.exe","dados/old.log"):
            p=a/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"fixture")
        return a,b
    def test_selective_preserve_old(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=self.fixture(Path(d))
            before={str(p.relative_to(a)):p.read_bytes() for p in a.rglob("*") if p.is_file()}
            r=migrate(a,b)
            self.assertTrue(r["new_pairing_required"])
            self.assertTrue((b/"dados/kiara.sqlite3").is_file())
            self.assertFalse((b/"dados/obs_password.dpapi").exists())
            self.assertFalse((b/"dados/mobile_operacional_v1").exists())
            self.assertFalse((b/"old.bat").exists())
            self.assertFalse((b/"ambiente_python").exists())
            self.assertFalse((b/"dados/old.log").exists())
            s=Store(b/"dados/kiara.sqlite3")
            try:self.assertTrue(s.setting("hold"))
            finally:s.close()
            self.assertEqual(before,{str(p.relative_to(a)):p.read_bytes() for p in a.rglob("*") if p.is_file()})
            with self.assertRaises(ValueError):migrate(a,b)
    def test_missing_art_blocks_before_writes(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=self.fixture(Path(d))
            (a/"kiara3/static/assets/kiara_espera.png").unlink()
            with self.assertRaises(ValueError):migrate(a,b)
            self.assertFalse((b/"dados").exists())
            self.assertFalse((b/"MIGRACAO_V13.json").exists())
    def test_wrong_version(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=self.fixture(Path(d))
            (a/"VERSAO3.json").write_text('{"product":"estudio-kiara-3","sequence":1}')
            with self.assertRaises(ValueError):migrate(a,b)
