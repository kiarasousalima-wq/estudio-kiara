import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from kiara3 import updater
from kiara3.release import TOP, build, sha256

REPO = "dono/repo"


def make_project(root, seq, extra=None):
    root.mkdir(parents=True)
    (root / "VERSAO3.json").write_text(json.dumps({"product": "estudio-kiara-3", "sequence": seq, "version": f"v{seq}"}))
    (root / "kiara3").mkdir()
    (root / "kiara3" / "__init__.py").write_text("x = 1\n")
    (root / "kiara3" / "static" / "assets").mkdir(parents=True)
    (root / "kiara3" / "static" / "assets" / "kiara.png").write_bytes(b"IMG")
    (root / "dados").mkdir()
    (root / "dados" / "kiara.sqlite3").write_bytes(b"DB")
    for name, text in (extra or {}).items():
        (root / name).write_text(text)
    return root


class FakeResp:
    def __init__(self, data, url):
        self.data, self.url = data, url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def geturl(self):
        return self.url

    def read(self, n=-1):
        return self.data[:n] if n >= 0 else self.data


def opener_for(meta, archive, final_host=None):
    def opener(request, timeout=0):
        url = request.full_url
        data = json.dumps(meta).encode() if url.endswith("LATEST3.json") else archive
        return FakeResp(data, f"https://{final_host}/x" if final_host else url)
    return opener


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.current = make_project(self.base / "atual" / "ESTUDIO_KIARA_3", 1)
        new = make_project(self.base / "novo", 2, {"extra.py": "y = 2\n"})
        zip_path, self.meta = build(new, self.base / "pub")
        self.archive = zip_path.read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_beside_current_keeps_data_and_images(self):
        (self.current / "config.json").write_text('{"agenda": "personalizada"}', encoding="utf-8")
        target = updater.install(self.current, REPO, opener_for(self.meta, self.archive))
        self.assertEqual(target.name, "ESTUDIO_KIARA_3_V2")
        self.assertEqual((target / "extra.py").read_text(), "y = 2\n")
        self.assertEqual((target / "dados" / "kiara.sqlite3").read_bytes(), b"DB")
        self.assertEqual((target / "kiara3" / "static" / "assets" / "kiara.png").read_bytes(), b"IMG")
        self.assertEqual((target / "config.json").read_text(encoding="utf-8"), '{"agenda": "personalizada"}')
        self.assertEqual(updater.local_sequence(self.current), 1)
        self.assertEqual(updater.local_sequence(target), 2)
        self.assertFalse(list(self.current.parent.glob(".kiara-update-*")))

    def test_public_package_has_no_data_or_images(self):
        names = zipfile.ZipFile(io.BytesIO(self.archive)).namelist()
        self.assertFalse([n for n in names if "/dados/" in n or "/assets/" in n or n.endswith(".sqlite3")])

    def test_update_preserves_personal_media_and_adds_missing_default_media(self):
        personal = {"assets/foto.png": b"personal photo",
                    "kiara3/static/media/encerramento.webm": b"personal closing"}
        for relative, data in personal.items():
            path = self.current / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        new = make_project(self.base / "new-media", 2)
        media = new / "kiara3/static/media"
        media.mkdir()
        (media / "encerramento.webm").write_bytes(b"new default closing")
        (media / "bingo.wav").write_bytes(b"new default effect")
        archive, meta = build(new, self.base / "pub-media")

        target = updater.install(self.current, REPO, opener_for(meta, archive.read_bytes()))

        for relative, data in personal.items():
            self.assertTrue((target / relative).is_file(), relative)
            self.assertEqual((target / relative).read_bytes(), data, relative)
        self.assertEqual((target / "kiara3/static/media/bingo.wav").read_bytes(), b"new default effect")

    def test_wrong_sha_is_refused(self):
        bad = dict(self.meta, sha256="0" * 64)
        with self.assertRaises(updater.UpdateError):
            updater.install(self.current, REPO, opener_for(bad, self.archive))
        self.assertFalse((self.current.parent / "ESTUDIO_KIARA_3_V2").exists())

    def test_tampered_member_is_refused_even_with_matching_sha(self):
        src = zipfile.ZipFile(io.BytesIO(self.archive))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for info in src.infolist():
                data = src.read(info.filename)
                z.writestr(info.filename, b"y = 666\n" if info.filename.endswith("extra.py") else data)
        tampered = out.getvalue()
        meta = dict(self.meta, sha256=sha256(tampered))
        with self.assertRaises(updater.UpdateError):
            updater.install(self.current, REPO, opener_for(meta, tampered))

    def test_path_traversal_is_refused(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr(f"{TOP}/../fora.txt", "x")
        data = out.getvalue()
        with self.assertRaises(updater.UpdateError):
            updater.verify_archive(data, 2, sha256(data))

    def test_same_version_and_running_server_are_refused(self):
        same = dict(self.meta, sequence=1)
        with self.assertRaises(updater.UpdateError):
            updater.install(self.current, REPO, opener_for(same, self.archive))
        with self.assertRaises(updater.UpdateError):
            updater.install(self.current, REPO, opener_for(self.meta, self.archive), running=lambda: True)

    def test_check_reports_availability(self):
        info = updater.check(self.current, REPO, opener_for(self.meta, self.archive))
        self.assertTrue(info["available"])
        self.assertEqual((info["current"], info["latest"]), (1, 2))

    def test_unexpected_host_is_refused(self):
        with self.assertRaises(updater.UpdateError):
            updater.check(self.current, REPO, opener_for(self.meta, self.archive, final_host="evil.example.com"))

    def test_repo_validation_and_no_overwrite_of_release(self):
        with self.assertRaises(updater.UpdateError):
            updater.validate_repo("../etc/passwd")
        new = make_project(self.base / "novo2", 2)
        with self.assertRaises(FileExistsError):
            build(new, self.base / "pub")


if __name__ == "__main__":
    unittest.main()

class DesktopUpdaterTests(unittest.TestCase):
    setUp = UpdaterTests.setUp
    tearDown = UpdaterTests.tearDown
    def test_update_promotes_existing_desktop_launcher(self):
        from instalar_kiara import promote_install
        # Add launcher files to the synthetic release, as a real package contains.
        new=self.base/'desktop-new'
        make_project(new,2,{name:'@echo off\n' for name in ('INICIAR_KIARA_3.bat','ATUALIZAR_KIARA_3.bat','PREPARAR_AMBIENTE.py','EXECUTAR_KIARA.bat')})
        archive,meta=build(new,self.base/'desktop-pub')
        (self.current/'INICIAR_KIARA_3.bat').write_text('@echo off\n')
        (self.current/'ATUALIZAR_KIARA_3.bat').write_text('@echo off\n')
        for name in ('PREPARAR_AMBIENTE.py','EXECUTAR_KIARA.bat'):(self.current/name).write_text('# fixture\n')
        promote_install(self.current)
        target=updater.install(self.current,REPO,opener_for(meta,archive.read_bytes()))
        pointer=self.current.parent/'current_program.txt'
        self.assertEqual(pointer.read_text('utf-8').strip(),str(target))
        self.assertIn('current_program.txt',(target.parent/'ABRIR_KIARA.bat').read_text())
        self.assertTrue(self.current.is_dir())
