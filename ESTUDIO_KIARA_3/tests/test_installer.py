import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import instalar_kiara as installer
import PREPARAR_AMBIENTE as setup


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="kiara installer ")
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve()
        self.source = self.home / "pacote extraido"
        self.target = self.home / "instalacao local" / "programa"
        self.source.mkdir()
        for relative in installer.REQUIRED:
            self.write(self.source / relative, "new " + relative)
        self.write(self.source / "kiara3/server.py", "new server")
        self.write(self.source / "config.json", '{"source": true}')

    @staticmethod
    def write(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def install(self, **options):
        return installer.install_package(self.source, self.target, shortcuts=False,
                                         running=lambda: False, **options)

    def test_install_preserves_preferences_data_media_models_and_extra_files(self):
        private = ("config.json", "dados/kiara.sqlite3", "modelos/voz/model.bin",
                   "kiara3/static/assets/logo.png", "assets/foto.png",
                   "kiara3/static/media/encerramento.webm", "minha_anotacao.txt")
        for relative in private:
            self.write(self.source / relative, "source private")
            self.write(self.target / relative, "user private")
        self.write(self.source / "dados/new.txt", "source missing")
        self.write(self.source / "kiara3/server.py", "updated program")
        self.write(self.target / "kiara3/server.py", "old program")
        self.write(self.source / "segredo.txt", "must not be shipped")
        self.assertEqual(self.install(), self.target)
        for relative in private:
            self.assertEqual((self.target / relative).read_text(), "user private")
        self.assertEqual((self.target / "dados/new.txt").read_text(), "source missing")
        self.assertEqual((self.target / "kiara3/server.py").read_text(), "updated program")
        self.assertFalse((self.target / "segredo.txt").exists())
        backups = list((self.target.parent / "backups-programa").glob("*/kiara3/server.py"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), "old program")
        self.assertEqual((self.target.parent / "current_program.txt").read_text().strip(), str(self.target))

    def test_first_install_copies_initial_config_and_private_media(self):
        self.write(self.source / "kiara3/static/assets/kiara.png", "default artwork")
        self.install()
        self.assertEqual((self.target / "config.json").read_text(), '{"source": true}')
        self.assertEqual((self.target / "kiara3/static/assets/kiara.png").read_text(), "default artwork")

    def test_same_source_and_destination_only_refreshes_pointer(self):
        self.install()
        self.write(self.target / "dados/my.db", "keep")
        installer.install_package(self.target, self.target, shortcuts=False, running=lambda: False)
        self.assertEqual((self.target / "dados/my.db").read_text(), "keep")
        self.assertFalse((self.target.parent / "backups-programa").exists())

    def test_failed_copy_is_staged_before_touching_installed_program(self):
        self.write(self.target / "kiara3/server.py", "old program")
        with patch.object(installer.shutil, "copy2", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.install()
        self.assertEqual((self.target / "kiara3/server.py").read_text(), "old program")
        self.assertFalse((self.target.parent / "current_program.txt").exists())

    def test_failed_promotion_of_staged_code_rolls_back_all_files(self):
        self.install()
        before = {str(path.relative_to(self.target)): path.read_bytes()
                  for path in self.target.rglob("*") if path.is_file()}
        self.write(self.source / "kiara3/server.py", "changed server")
        self.write(self.source / "A_NOVO.py", "new file must disappear")
        original_replace = Path.replace
        failed = False

        def replace(path, target):
            nonlocal failed
            if not failed and ".kiara-install-" in str(path) and path.name == "server.py":
                failed = True
                raise OSError("commit failed")
            return original_replace(path, target)

        with patch.object(Path, "replace", replace):
            with self.assertRaisesRegex(OSError, "commit failed"):
                self.install()
        after = {str(path.relative_to(self.target)): path.read_bytes()
                 for path in self.target.rglob("*") if path.is_file()}
        self.assertEqual(after, before)

    def test_install_is_blocked_while_studio_is_open(self):
        with self.assertRaisesRegex(RuntimeError, "Feche o estúdio"):
            installer.install_package(self.source, self.target, shortcuts=False, running=lambda: True)
        self.assertFalse(self.target.exists())

    def test_pointer_publication_failure_restores_installed_code_and_user_files(self):
        self.install()
        self.write(self.target / "minha_anotacao.txt", "user note")
        self.write(self.target / "dados/kiara.sqlite3", "user database")
        before = {str(path.relative_to(self.target)): path.read_bytes()
                  for path in self.target.rglob("*") if path.is_file()}
        home = self.target.parent
        names = ("current_program.txt", "ABRIR_KIARA.bat", "PROCURAR_ATUALIZACOES.bat")
        before_launchers = {name: (home / name).read_bytes() for name in names}
        self.write(self.source / "kiara3/server.py", "changed server")
        self.write(self.source / "A_NOVO.py", "new program file")
        write_atomic = installer._write_atomic

        def fail_pointer(path, data):
            if path.name == "current_program.txt":
                raise OSError("pointer publication failed")
            return write_atomic(path, data)

        with patch.object(installer, "_write_atomic", fail_pointer):
            with self.assertRaisesRegex(OSError, "pointer publication failed"):
                self.install()
        after = {str(path.relative_to(self.target)): path.read_bytes()
                 for path in self.target.rglob("*") if path.is_file()}
        self.assertEqual(after, before)
        self.assertEqual({name: (home / name).read_bytes() for name in names}, before_launchers)

    def test_new_version_changes_stable_pointer_and_preserves_old_version(self):
        self.install()
        next_version = self.target.parent / "ESTUDIO_KIARA_3_V999"
        installer.install_package(self.source, next_version, shortcuts=False, running=lambda: False)
        self.assertTrue((self.target / "kiara3/server.py").is_file())
        self.assertEqual((self.target.parent / "current_program.txt").read_text().strip(), str(next_version))
        for name in ("ABRIR_KIARA.bat", "PROCURAR_ATUALIZACOES.bat"):
            launcher = (self.target.parent / name).read_text()
            self.assertIn('set /p "KIARA_PROGRAM="<"%~dp0current_program.txt"', launcher)
            self.assertIn('cd /d "%KIARA_PROGRAM%"', launcher)
            self.assertIn("DisableDelayedExpansion", launcher)
            self.assertNotIn(str(self.target), launcher)

    def test_pointer_failure_restores_existing_pointer_and_launchers(self):
        self.install()
        home = self.target.parent
        names = ("current_program.txt", "ABRIR_KIARA.bat", "PROCURAR_ATUALIZACOES.bat")
        before = {name: (home / name).read_bytes() for name in names}
        self.write(home / "ABRIR_KIARA.bat", "old custom launcher")
        before["ABRIR_KIARA.bat"] = b"old custom launcher"
        write_atomic = installer._write_atomic

        def fail_pointer(path, data):
            if path.name == "current_program.txt":
                raise OSError("pointer failed")
            return write_atomic(path, data)

        with patch.object(installer, "_write_atomic", fail_pointer):
            with self.assertRaisesRegex(OSError, "pointer failed"):
                installer.promote_install(self.target)
        self.assertEqual({name: (home / name).read_bytes() for name in names}, before)

    def test_shortcut_quotes_spaces_apostrophes_and_uses_windows_desktop(self):
        root = self.home / "Wesley's Kiara & voz" / "programa"
        script = installer.shortcut_script(root)
        self.assertIn("[Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)", script)
        self.assertIn("New-Object -ComObject WScript.Shell", script)
        self.assertIn("'cmd.exe'", script)
        self.assertIn('/d /v:off /s /c ""' + str(root.parent).replace("'", "''"), script)
        self.assertIn("$link.WorkingDirectory = '" + str(root.parent).replace("'", "''") + "'", script)
        self.assertIn("ABRIR_KIARA.bat", script)
        self.assertIn("PROCURAR_ATUALIZACOES.bat", script)
        self.assertNotIn("OneDrive", script)

    def test_symlink_source_cannot_import_outside_package(self):
        outside = self.home / "private.txt"
        outside.write_text("secret")
        link = self.source / "LEAK.py"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(RuntimeError, "links simbólicos"):
            self.install()

    def test_missing_required_file_does_not_change_destination(self):
        (self.source / "VERSAO3.json").unlink()
        with self.assertRaisesRegex(RuntimeError, "Pacote incompleto"):
            self.install()
        self.assertFalse(self.target.exists())

    def test_installer_and_core_use_existing_python312_bootstrap(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("call EXECUTAR_KIARA.bat --install", (root / "INSTALAR_KIARA.bat").read_text())
        self.assertIn("websockets>=14,<17", (root / "requirements-core.txt").read_text())
        runtime = Path("isolated-runtime/Scripts/python.exe")
        with patch.object(setup, "ROOT", self.source), \
             patch.object(setup, "os", SimpleNamespace(name="nt")), \
             patch.object(setup, "ensure_runtime", return_value=runtime) as choose, \
             patch.object(installer, "studio_running", return_value=False), \
             patch.object(setup.subprocess, "run", return_value=SimpleNamespace(returncode=1)) as check, \
             patch.object(setup, "run") as run, \
             patch.object(installer, "install_package", return_value=self.target) as install:
            self.assertEqual(setup.main(["--install"]), 0)
        choose.assert_called_once()
        self.assertEqual(check.call_args.args[0][0], str(runtime))
        self.assertIn("websockets", check.call_args.args[0][-1])
        self.assertIn("requirements-core.txt", run.call_args.args[0][-1])
        install.assert_called_once_with(self.source)

    def test_bootstrap_install_blocks_runtime_changes_during_live(self):
        with patch.object(setup, "ROOT", self.source), \
             patch.object(setup, "os", SimpleNamespace(name="nt")), \
             patch.object(setup, "ensure_runtime") as choose, \
             patch.object(installer, "studio_running", return_value=True):
            self.assertEqual(setup.main(["--install"]), 1)
        choose.assert_not_called()

    @unittest.skipUnless(os.name == "nt" and os.environ.get("KIARA_TEST_WINDOWS_SHORTCUTS") == "1",
                         "optional real Windows COM shortcut test")
    def test_windows_real_shortcuts_in_isolated_desktop(self):
        desktop = self.home / "test desktop"
        desktop.mkdir()
        script = installer.shortcut_script(self.target)
        script = script.replace(
            "$desktop = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)",
            "$desktop = " + installer._literal(desktop))
        script += ("\n$result = $shell.CreateShortcut((Join-Path $desktop 'Palpites Hoje da Kiara.lnk'))\n"
                   "@{target=$result.TargetPath; arguments=$result.Arguments; working=$result.WorkingDirectory} | ConvertTo-Json")
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                                capture_output=True, text=True, check=True)
        shortcut = json.loads(result.stdout)
        self.assertTrue(shortcut["target"].lower().endswith("\\cmd.exe"))
        self.assertEqual(shortcut["working"], str(self.target.parent))
        self.assertIn(str(self.target.parent / "ABRIR_KIARA.bat"), shortcut["arguments"])


if __name__ == "__main__":
    unittest.main()
