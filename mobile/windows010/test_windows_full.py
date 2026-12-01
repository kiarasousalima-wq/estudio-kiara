"""Windows-only integration test for exact 0.10 persisted server.
All identities are disposable. No production adapters, real OBS or real account.
"""
import os, sys, unittest, tempfile, subprocess
from pathlib import Path
from persistent_tls import DPAPI
from test_console_pareamento import ConsoleTests

class ConsoleDPAPITests(ConsoleTests):
    def setUp(self):
        super().setUp()
        self.protector=DPAPI()

class LauncherTests(unittest.TestCase):
    def test_bat_launch_and_exit_preserves_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            env={**os.environ,'LOCALAPPDATA':tmp,'PYTHONUNBUFFERED':'1','PYTHONUTF8':'1'}
            bat=Path(__file__).with_name('ABRIR_PAREAMENTO_ENSAIO.bat')
            root=Path(tmp)/'Kiara'/'Mobile010Ensaio'
            identity=root/'identity.dpapi'
            def run():
                r=subprocess.run(['cmd.exe','/d','/c','call',str(bat)],input=b'S\r\nS\r\n\r\n',capture_output=True,env=env,timeout=30)
                data=r.stdout.decode('utf-8',errors='replace')
                self.assertEqual(r.returncode,0,data[-1000:])
                self.assertIn('Ensaio encerrado.',data)
                self.assertTrue(identity.is_file())
            run();original=identity.read_bytes()
            run();self.assertEqual(identity.read_bytes(),original)

if __name__=='__main__':
    if os.name!='nt':raise SystemExit('Windows mandatory; do not substitute a simulated DPAPI')
    suite=unittest.TestSuite()
    loader=unittest.defaultTestLoader
    suite.addTests(loader.loadTestsFromName('test_persistent_tls.PersistentTests'))
    suite.addTests(loader.loadTestsFromName('test_guarded_lan.GuardedTests'))
    suite.addTests(loader.loadTestsFromTestCase(ConsoleDPAPITests))
    suite.addTests(loader.loadTestsFromTestCase(LauncherTests))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():raise SystemExit(1)
