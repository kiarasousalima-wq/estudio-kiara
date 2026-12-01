"""Regression of the local panel administration using the actual server.
Windows DPAPI/HTTPS; no OBS changes or live data.
"""
import http.client,json,os,socket,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store
from kiara3.mobile_lan import PORT,PAIR,STATE,PREP_REAL
from kiara3.mobile_admin import route_host
from test_operational_windows import call

class LocalMobileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/"test.sqlite3")
        self.addCleanup(self.store.close)
        self.server=KiaraServer(("127.0.0.1",0),self.store,{"sources":[]})
        t=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":.05},daemon=True);t.start()
        def close():
            self.server.shutdown();self.server.server_close();t.join(5)
        self.addCleanup(close)
    def req(self,action,body={},token=True,host=None,origin=None):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=15)
        headers={"Content-Type":"application/json","X-Kiara-Token":self.server.token if token else "bad"}
        if host:headers["Host"]=host
        if origin:headers["Origin"]=origin
        try:
            c.request("POST","/api/mobile/"+action,json.dumps(body),headers)
            r=c.getresponse();return r.status,json.loads(r.read())
        finally:c.close()
    def test_local_only_panel_and_lifecycle(self):
        self.assertEqual(self.req("status"),(200,{"active":False,"paired":False,"enabled":False,"fault":False}))
        self.assertIsNone(self.server.mobile_admin.service)
        self.assertEqual(self.req("start",token=False)[0],403)
        self.assertEqual(self.req("start",host="external.invalid")[0],403)
        self.assertEqual(self.req("start",origin="https://external.invalid")[0],403)
        self.assertIsNone(self.server.mobile_admin.service)
        self.assertEqual(self.req("start")[0],200)
        service=self.server.mobile_admin.service
        lan=service.lan
        self.assertFalse(lan.control.enabled)
        self.assertEqual(self.req("enable",{"confirm":"OPERACAO REAL"})[0],503)
        self.assertEqual(self.req("pair",{"extra":True})[0],400)
        status,data=self.req("pair");self.assertEqual(status,200)
        payload=data["pairing"]
        self.assertEqual(payload.split("|")[0],"KIARA2")
        status,data=call(lan,PAIR,{"pairing":payload.split("|")[-1]})
        self.assertEqual(status,200);token=data["token"]
        self.assertEqual(self.req("status")[1],{"active":True,"paired":True,"enabled":False,"fault":False})
        self.assertEqual(self.req("enable",{"confirm":"wrong"})[0],400)
        self.assertEqual(self.req("enable",{"confirm":"OPERACAO REAL"})[1]["enabled"],True)
        status,data=call(lan,PREP_REAL,{"action":"ativar_emergencia"},token)
        self.assertEqual(status,200)
        self.assertEqual(self.req("disable")[1]["enabled"],False)
        self.assertEqual(self.req("revoke",{"confirm":"REVOGAR"})[1]["paired"],False)
        self.assertEqual(call(lan,STATE,token=token)[0],403)
        self.assertEqual(self.req("stop")[1]["active"],False)
        self.assertFalse(service.thread.is_alive())
        self.assertIsNone(self.server.mobile_admin.service)
        self.assertFalse(self.store.setting("hold"))
    def test_panel_source_and_no_listener_on_open(self):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            c.request("GET","/painel")
            r=c.getresponse();text=r.read().decode()
            self.assertEqual(r.status,200)
            self.assertIn("mobile-operational-panel",text)
            self.assertIn("/static/mobile_operational.js",text)
            self.assertIn("obs-connection-panel",text)
        finally:c.close()
        self.assertIsNone(self.server.mobile_admin.service)
    def test_server_close_stops_owned_listener(self):
        self.assertEqual(self.req("start")[0],200)
        s=self.server.mobile_admin.service
        self.server.mobile_admin.close()
        self.assertFalse(s.thread.is_alive())
        self.assertTrue(s.lan.closing)
        self.assertEqual(self.req("start")[0],503)
if __name__=="__main__":
    assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
    unittest.main(verbosity=2)
