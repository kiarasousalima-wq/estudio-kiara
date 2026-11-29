import unittest
import io
import contextlib
import sys
from pathlib import Path
from unittest.mock import patch
import PREPARAR_AMBIENTE as setup
class RuntimeSetupTests(unittest.TestCase):
 def test_rejects_reported_python315t_and_32bit(self):
  base={'version':[3,12],'bits':64,'implementation':'cpython','machine':'AMD64','free_threaded':False}
  self.assertTrue(setup.compatible(base))
  for change in ({'version':[3,15],'free_threaded':True},{'bits':32},{'free_threaded':True},{'implementation':'pypy'},{'machine':'ARM64'}):self.assertFalse(setup.compatible({**base,**change}))
 def test_chooses_312_after_incompatible_default(self):
  info={'version':[3,12],'bits':64,'implementation':'cpython','machine':'AMD64','free_threaded':False}
  probe=lambda c:info if c==['py','-3.12'] else {**info,'version':[3,15],'free_threaded':True}
  self.assertEqual(setup.choose([['python'],['py','-3.12']],probe),['py','-3.12'])
  self.assertIsNone(setup.choose([['python']],probe))
 def test_binary_only_install_and_same_bootstrap(self):
  self.assertIn('--only-binary=:all:',setup.binary_install(Path('runtime/python.exe'),'requirements-capture.txt'))
  root=Path(__file__).resolve().parents[1]
  for name in ['INSTALAR_CAPTURA.bat','INICIAR_KIARA_3.bat']:self.assertIn('EXECUTAR_KIARA.bat',(root/name).read_text())
  self.assertIn('--capture %*',(root/'INSTALAR_CAPTURA.bat').read_text())
 def test_runtime_lives_outside_release_folder(self):
  with patch.dict('os.environ',{'LOCALAPPDATA':'C:/Local'}):self.assertEqual(setup.runtime_dir(),Path('C:/Local/PalpitesHojeDaKiara/runtime-py312'))

class WindowsConsoleTests(unittest.TestCase):
 def test_unicode_progress_does_not_crash_legacy_console(self):
  data=io.BytesIO();stream=io.TextIOWrapper(data,encoding='cp1252',errors='strict')
  with contextlib.redirect_stdout(stream):
   setup.configure_console()
   setup.run([sys.executable,'-X','utf8','-c',"print('progress \u2588\u2588')"],io.StringIO())
   stream.flush()
  self.assertIn(b'progress ??',data.getvalue())
