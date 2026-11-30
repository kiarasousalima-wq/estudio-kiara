"""Regression evidence for a known limitation: observed state is not atomic.
Only uses the existing temporary 4.2.1 fixture, never an installed desktop.
A passing diagnostic means the limitation was reproduced, NOT that it is fixed.
"""
import unittest
from test0542_integrated import IntegratedTests

class ConcurrencyAudit(IntegratedTests):
    def test_panel_changes_after_revision_check(self):
        confirmation=self.prepare()
        apply_original=self.backend.apply
        original=self.fx.store.setting("publishing")
        def interposed(path,payload):
            # Exactly between policy acceptance and actual desktop action.
            code,reply=self.fx.request("POST","/api/settings",
                {"key":"publishing","value":not original},self.fx.server.token)
            self.assertEqual(code,200)
            self.assertTrue(reply["ok"])
            return apply_original(path,payload)
        self.backend.apply=interposed
        self.assertEqual(self.call("confirmar",confirmation)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        self.assertEqual(self.fx.store.setting("publishing"),not original)
        print("REPRODUZIDO: alteração concorrente do painel não invalida confirmação já admitida",flush=True)
    def test_panel_changes_and_restores_state(self):
        confirmation=self.prepare()
        original=self.fx.store.setting("publishing")
        for value in (not original,original):
            code,reply=self.fx.request("POST","/api/settings",
                {"key":"publishing","value":value},self.fx.server.token)
            self.assertEqual(code,200)
            self.assertTrue(reply["ok"])
        self.assertEqual(self.call("confirmar",confirmation)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        print("REPRODUZIDO: alteração e restauração do estado não é detectada pela impressão digital",flush=True)

if __name__=="__main__":
    suite=unittest.TestSuite(ConcurrencyAudit(name) for name in (
        "test_panel_changes_after_revision_check",
        "test_panel_changes_and_restores_state"))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
