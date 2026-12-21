"""Opening OBS requires the actual local program; tests never start a stream."""
import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import patch

from kiara3 import obs_launcher


class ObsLauncherTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='nt','Windows tasklist required')
    def test_real_windows_process_probe_is_read_only(self):
        self.assertIsInstance(obs_launcher._running(),bool)

    def test_only_installed_obs_binary_is_eligible(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            valid=root/'obs-studio'/'bin'/'64bit'/'obs64.exe'
            valid.parent.mkdir(parents=True)
            valid.write_bytes(b'test')
            wrong=root/'other'/'obs64.exe'
            wrong.parent.mkdir()
            wrong.write_bytes(b'test')
            with patch.object(obs_launcher,'_candidates',return_value=iter((wrong,valid))):
                self.assertEqual(obs_launcher._locate(),valid)

    def test_already_running_does_not_spawn_duplicate(self):
        with patch.object(obs_launcher,'_running',return_value=True),patch.object(obs_launcher.subprocess,'Popen') as spawn:
            self.assertEqual(obs_launcher.open_obs(system='nt'),'ja_aberto')
            spawn.assert_not_called()

    def test_launch_uses_obs_working_directory_without_streaming_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            exe=Path(directory)/'obs-studio'/'bin'/'64bit'/'obs64.exe'
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b'test')
            with patch.object(obs_launcher,'_running',side_effect=[False,True]),\
                 patch.object(obs_launcher,'_locate',return_value=exe),\
                 patch.object(obs_launcher.subprocess,'Popen') as spawn,\
                 patch.object(obs_launcher.time,'sleep'):
                self.assertEqual(obs_launcher.open_obs(system='nt'),'iniciado')
                args,kwargs=spawn.call_args
                self.assertEqual(args[0],[str(exe)])
                self.assertEqual(kwargs['cwd'],str(exe.parent))

    def test_missing_or_failed_start_is_not_verified(self):
        with patch.object(obs_launcher,'_running',return_value=False),\
             patch.object(obs_launcher,'_locate',return_value=None):
            self.assertEqual(obs_launcher.open_obs(system='nt'),'nao_encontrado')
        with patch.object(obs_launcher,'_running',return_value=False),\
             patch.object(obs_launcher,'_locate',return_value=Path('obs-studio/bin/64bit/obs64.exe')),\
             patch.object(obs_launcher.subprocess,'Popen'),patch.object(obs_launcher.time,'sleep'):
            self.assertEqual(obs_launcher.open_obs(system='nt'),'falha')


if __name__=='__main__':unittest.main()
