import json, tempfile, unittest, threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from kiara3.obs_setup import local_settings
from kiara3.obs_auto import AutoOBS
from kiara3.obs import OBS
from kiara3.obs_coordinator import ObsCoordinator

class OBSLocalConfigTests(unittest.TestCase):
    def test_legacy_ini(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"obs-studio";p.mkdir()
            (p/"global.ini").write_text("[OBSWebSocket]\nServerEnabled=true\nAuthRequired=true\nServerPort=4465\nServerPassword=local%fixture\n")
            self.assertEqual(local_settings(d),{"host":"127.0.0.1","port":4465,"password":"local%fixture"})
    def test_modern_precedence_and_disabled_no_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"obs-studio";p.mkdir()
            (p/"global.ini").write_text("[OBSWebSocket]\nServerEnabled=true\nAuthRequired=true\nServerPort=4465\nServerPassword=old\n")
            q=p/"plugin_config/obs-websocket/config.json";q.parent.mkdir(parents=True)
            cfg={"server_enabled":True,"auth_required":True,"server_port":4470,"server_password":"new"}
            q.write_text(json.dumps(cfg));self.assertEqual(local_settings(d)["port"],4470)
            cfg["server_enabled"]=False;q.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):local_settings(d)
    def test_disconnect_prevents_reconnect_and_launch(self):
        o=OBS({});o.disconnect()
        s=SimpleNamespace(obs=o,obs_manual_scene=None,stop_event=threading.Event())
        s.obs_coordinator=ObsCoordinator(s)
        def forbidden():raise AssertionError("must respect disconnect")
        a=AutoOBS(s,settings=forbidden,launcher=forbidden)
        a.tick();self.assertEqual(a.snapshot()["phase"],"pausado")
    def test_launch_once_while_unavailable_and_no_password_retention(self):
        o=OBS({});s=SimpleNamespace(obs=o,obs_manual_scene=None,stop_event=threading.Event())
        s.obs_coordinator=ObsCoordinator(s)
        called=[]
        a=AutoOBS(s,settings=lambda:{"port":4465,"password":"fake"},launcher=lambda:called.append(1) or "iniciado")
        with patch.object(o,"status",return_value={"connected":False,"error":"fixture"}):
            a.tick();a.tick()
        self.assertEqual(called,[1]);self.assertIsNone(o._password)
        self.assertEqual(o.config["port"],4455)
