"""R2 native reconnect regression. Synthetic credentials and OBS transport only."""
import secrets
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from kiara3.mobile_control import NativeBackend, NativeControl, PREP, CONF
from kiara3.obs import OBS

class NativeReconnectTests(unittest.TestCase):
    def make(self, settings):
        obs=OBS({})
        obs.disconnect()
        s=SimpleNamespace(obs=obs, store=None,
            obs_coordinator=SimpleNamespace(lock=threading.RLock()),
            control_revision=lambda:(0,0),
            obs_auto=SimpleNamespace(settings=settings))
        actor=secrets.token_urlsafe(32)
        control=NativeControl(NativeBackend(s),lambda t:t==actor)
        control.set_control(True)
        def command():
            code,ticket=control.handle(PREP,{"action":"conectar_obs"},actor)
            self.assertEqual(code,200)
            body={"action":"conectar_obs","confirmation":ticket["confirmation"]}
            result=control.handle(CONF,body,actor)
            self.assertEqual(control.handle(CONF,body,actor)[0],409)
            return result
        return obs,command

    def test_explicit_reconnect_reads_current_port_and_password(self):
        obs,command=self.make(lambda:{"port":4465,"password":"fixture-only"})
        def status():
            if obs.config["port"]==4465 and obs._password=="fixture-only":
                return {"connected":True}
            return {"connected":False,"error":"Informe a senha WebSocket"}
        with patch.object(obs,"status",side_effect=status):
            code,result=command()
        self.assertEqual(code,200)
        self.assertEqual(result["effect"],"conectado")
        self.assertTrue(obs._enabled)
        self.assertNotIn("fixture-only",str(result))

    def test_failed_fallback_restores_settings_and_reports_failure(self):
        obs,command=self.make(lambda:{"port":4465,"password":"fixture-only"})
        with patch.object(obs,"status",return_value={"connected":False,"error":"OBS recusou a senha"}):
            code,result=command()
        self.assertEqual(code,503)
        self.assertEqual(result["reason"],"senha_necessaria")
        self.assertEqual(obs.config["port"],4455)
        self.assertIsNone(obs._password)

    def test_unavailable_local_configuration_does_not_hide_initial_error(self):
        def unavailable():raise ValueError("fixture")
        obs,command=self.make(unavailable)
        with patch.object(obs,"status",return_value={"connected":False,"error":"habilite o servidor WebSocket"}):
            code,result=command()
        self.assertEqual(code,503)
        self.assertEqual(result["reason"],"websocket_indisponivel")

    def test_existing_connection_does_not_read_local_settings(self):
        def forbidden():raise AssertionError("unexpected local read")
        obs,command=self.make(forbidden)
        with patch.object(obs,"status",return_value={"connected":True}):
            code,result=command()
        self.assertEqual(code,200)
        self.assertEqual(result["effect"],"conectado")

if __name__=="__main__":
    unittest.main()
