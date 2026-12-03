import json,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store

class PrepareEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.path=self.root/"config.json"
        self.initial={"obs":{"scene_map":{}},"agenda":{"weekly":[]},"sentinel":{"keep":True}}
        self.path.write_text(json.dumps(self.initial),encoding="utf-8")
        self.store=Store(self.root/"kiara.sqlite3")
        self.s=KiaraServer(("127.0.0.1",0),self.store,self.initial,self.path)
        self.worker=threading.Thread(target=self.s.serve_forever,kwargs={"poll_interval":.01},daemon=True)
        self.worker.start()
    def tearDown(self):
        self.s.shutdown();self.worker.join();self.s.server_close();self.store.close();self.tmp.cleanup()
    def post(self,data=None,token=True):
        data={"confirm":"PREPARAR KIARA","use_local_config":True} if data is None else data
        r=Request(f"http://127.0.0.1:{self.s.server_port}/api/obs/prepare-output",data=json.dumps(data).encode(),headers={"Content-Type":"application/json","X-Kiara-Token":self.s.token if token else "wrong"})
        try:
            with urlopen(r,timeout=5) as f:return f.status,json.load(f)
        except HTTPError as e:return e.code,json.load(e)
    def fake_prepare(self,server,allow):
        self.assertTrue(allow)
        server.obs.configure({"password":"fixture-only-not-a-real-password"})
        return {"scene":"Cena Kiara","source":"Fonte Kiara","verified":True,"muted":True}
    def test_local_auth_and_confirmation(self):
        with patch("kiara3.obs_setup.connect_and_prepare") as prepare:
            self.assertEqual(self.post(token=False)[0],403)
            self.assertEqual(self.post({})[0],400)
            self.assertEqual(self.post({"confirm":"PREPARAR KIARA","use_local_config":"true"})[0],400)
            prepare.assert_not_called()
    def test_preserve_data_and_clear_stale_credential(self):
        self.s.obs.configure({"password":"old-fixture-password"})
        self.store.set_setting("hold",True)
        with patch("kiara3.obs_setup.connect_and_prepare",side_effect=self.fake_prepare),patch.object(self.s.obs_coordinator,"manual",return_value="observed") as manual,patch.object(self.s.obs_credentials,"forget") as forget:
            status,data=self.post()
        self.assertEqual(status,200,data);self.assertTrue(data["selected"]);self.assertTrue(data["map_created"])
        manual.assert_called_once_with("Cena Kiara");forget.assert_called_once_with()
        config=json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(config["sentinel"],self.initial["sentinel"])
        self.assertEqual(config["agenda"],self.initial["agenda"])
        self.assertEqual(set(config["obs"]["scene_map"].values()),{"Cena Kiara"})
        self.assertTrue(self.store.setting("hold"))
        self.assertNotIn("fixture-only",json.dumps(config))
        self.assertNotIn("fixture-only",json.dumps(data))
    def test_existing_map_is_preserved(self):
        self.s.obs.configure({"scene_map":{"espera":"Minha cena"}})
        with patch("kiara3.obs_setup.connect_and_prepare",side_effect=self.fake_prepare),patch.object(self.s.obs_coordinator,"manual",return_value="observed"),patch.object(self.s.obs_credentials,"forget"):
            status,data=self.post()
        self.assertEqual(status,200,data);self.assertFalse(data["map_created"])
        self.assertEqual(self.s.obs.config["scene_map"]["espera"],"Minha cena")
    def test_failed_setup_does_not_persist_or_select(self):
        with patch("kiara3.obs_setup.connect_and_prepare",side_effect=ValueError("Bloqueado")),patch.object(self.s.obs_coordinator,"manual") as manual:
            self.assertEqual(self.post()[0],400)
            manual.assert_not_called()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")),self.initial)
