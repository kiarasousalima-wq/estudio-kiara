"""Run exact packaged candidate on disposable Windows CI, with synthetic ingress headers."""
import copy
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from isolated_candidate import Candidate,MANUAL,AUTO
from test05448_atomic_session import BASE,LOGIN,HOST

class CandidateTest(unittest.TestCase):
    def test_full_candidate(self):
        with tempfile.TemporaryDirectory(prefix="kiara-candidate-ci-") as tmp:
            c=Candidate(Path(tmp),Path(sys.argv[1]).resolve())
            try:
                cfg=copy.deepcopy(BASE)
                key=c.open(LOGIN,HOST,lambda:cfg,port=0)
                thread=threading.Thread(target=c.ingress.serve_forever,kwargs={"poll_interval":.02})
                thread.start()
                def call(action,body=None,secret=key,identity=LOGIN):
                    conn=http.client.HTTPConnection("127.0.0.1",c.ingress.server_port,timeout=12)
                    try:
                        headers={"Host":HOST+":8444","Authorization":"Bearer "+secret,
                                 "Tailscale-User-Login":identity,"X-Forwarded-Proto":"https"}
                        if body is not None:headers["Content-Type"]="application/json"
                        conn.request("GET" if body is None else "POST","/ensaio/"+action,
                                     body=None if body is None else json.dumps(body),headers=headers)
                        r=conn.getresponse()
                        return r.status,json.loads(r.read())
                    finally:conn.close()
                def prepare(action):
                    code,data=call("preparar",{"action":action})
                    self.assertEqual(code,200,data)
                    return {"action":action,"confirmation":data["confirmation"]}
                try:
                    self.assertEqual(c.obs.status()["scene"],MANUAL)
                    self.assertEqual(call("estado",secret="incorrect")[0],403)
                    self.assertEqual(call("estado",identity="other@example.invalid")[0],403)
                    self.assertEqual(call("estado")[0],200)
                    t=prepare("ativar_emergencia")
                    self.assertEqual(call("confirmar",t)[0],200)
                    self.assertTrue(c.fx.store.setting("hold"))
                    self.assertEqual(call("confirmar",t)[0],409)
                    t=prepare("obs_automatico")
                    code,data=call("confirmar",t)
                    self.assertEqual(code,200,data)
                    self.assertEqual(c.obs.status()["scene"],AUTO)
                    self.assertEqual(call("confirmar",t)[0],409)
                    cfg["AllowFunnel"]={HOST+":8444":True}
                    self.assertEqual(call("estado")[0],403)
                    self.assertEqual(c.coordinator.manual(MANUAL),"observed")
                    self.assertEqual(c.obs.status()["scene"],MANUAL)
                    print("PASS: packaged Windows candidate private ingress + real isolated OBS",flush=True)
                finally:
                    c.ingress.shutdown();thread.join(5)
            finally:c.close()
            self.assertIsNotNone(c.process.poll())

if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]],verbosity=2)
