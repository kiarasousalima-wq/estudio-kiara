import unittest
import tempfile
from kiara3.build_identity import expected,exact_health,bind_guard,legacy_guards,PORT,MOBILE_PORT

class IdentityTests(unittest.TestCase):
    def test_old_health_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            ident=expected(d,"a"*32)
            self.assertFalse(exact_health({"ok":True,"version":"4.2.1"},ident))
            self.assertTrue(exact_health({"ok":True,**ident},ident))
            self.assertFalse(exact_health({"ok":True,**ident,"run_id":"b"*32},ident))
    def test_same_release_different_installation_rejected(self):
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            i=expected(a,"a"*32);j=expected(b,"a"*32)
            self.assertNotEqual(i["installation_id"],j["installation_id"])
            self.assertFalse(exact_health({"ok":True,**j},i))
    def test_ports_kept_distinct(self):
        self.assertEqual(PORT,8813)
        self.assertEqual(MOBILE_PORT,18796)
    def test_conflict_and_release(self):
        sock=bind_guard(0)
        port=sock.getsockname()[1]
        try:
            with self.assertRaises(RuntimeError):
                with legacy_guards((port,),None):pass
        finally:sock.close()
        with legacy_guards((port,),None):
            with self.assertRaises(RuntimeError):bind_guard(port)
        bind_guard(port).close()
    def test_guard_releases_on_second_conflict(self):
        a=bind_guard(0);b=bind_guard(0)
        free=a.getsockname()[1];used=b.getsockname()[1];a.close()
        try:
            with self.assertRaises(RuntimeError):
                with legacy_guards((free,used),None):pass
            bind_guard(free).close()
        finally:b.close()
