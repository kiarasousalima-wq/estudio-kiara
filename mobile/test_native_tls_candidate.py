"""Native candidate + exact R3 transport in Windows CI only.
No production listener, no installed data. Original APK wire format remains
simulation-only: the transport is intentionally not an operator entry point.
"""
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store
from kiara3.mobile_control import NativeBackend,NativeControl,PREP,CONF
from guarded_lan import GuardedLanLab
from pairing_lan import LanHandler,Simulation
from native_tls_lab import Handler
from isolated_candidate import OwnedOBS,extract_verified,free_port
from lan_homologation012 import disposable_root
from test011_windows_obs import call,host_ip
from test054416_real_obs import MANUAL,AUTO,PORT,require_inactive

class NativeHandler(LanHandler):
    def do_POST(self):
        if self.path in (PREP,CONF):return Handler.do_POST(self)
        return super().do_POST()
    def do_GET(self):
        if not self.valid() or self.headers.get_all("Content-Length") not in (None,["0"]):
            return self.reply(403,{"error":"transporte"})
        with self.server.lock:
            token=self.token()
            if not token or not self.server.authorized(token):
                return self.reply(403,{"error":"acesso"})
            if self.path=="/ensaio/obs":
                return self.reply(200,{"simulation":True,"obs":self.server.backend.obs_mode()})
            if self.path=="/ensaio/estado":
                return self.reply(200,{"simulation":True,"hold":self.server.backend.hold})
            return self.reply(404,{"error":"rota"})

class CITransport(GuardedLanLab):
    def __init__(self,root,server,host):
        if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")!="true":
            raise RuntimeError("Windows CI only")
        if server.server_address[0]!="127.0.0.1" or server.server_port==8790:
            raise RuntimeError("disposable server required")
        if not isinstance(server.obs,OwnedOBS) or server.obs.process.poll() is not None:
            raise RuntimeError("owned isolated OBS required")
        super().__init__(root,Simulation(),host)
        self.backend=NativeBackend(server)
        self.control=NativeControl(self.backend,self.authorized)
        self.RequestHandlerClass=NativeHandler
    def set_control(self,enabled):
        with self.lock:self.control.set_control(enabled)
    def revoke(self):
        with self.lock:
            self.set_control(False)
            super().revoke()

def serve(stack,s):
    stack.callback(s.server_close)
    t=threading.Thread(target=s.serve_forever,kwargs={"poll_interval":.05},daemon=True)
    t.start()
    def stop():
        s.shutdown();t.join(6)
        assert not t.is_alive()
    stack.callback(stop)

def post(server,path,data):
    c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=10)
    try:
        c.request("POST",path,json.dumps(data),{"Content-Type":"application/json","X-Kiara-Token":server.token})
        r=c.getresponse();return r.status,json.loads(r.read())
    finally:c.close()

def start_obs(root,archive,stack):
    free_port()
    exe=extract_verified(archive,root/"portable")
    config=exe.parent.parent.parent/"config"/"obs-studio"
    config.mkdir(parents=True,exist_ok=False)
    password=secrets.token_urlsafe(24)
    (config/"global.ini").write_text("[General]\nFirstRun=true\n[OBSWebSocket]\nFirstLoad=false\nServerEnabled=true\nServerPort=4465\nAlertsEnabled=false\nAuthRequired=true\nServerPassword="+password+"\n",encoding="ascii")
    process=subprocess.Popen([str(exe),"--portable","--multi","--disable-shutdown-check","--websocket_port",str(PORT),"--websocket_ipv4_only"],cwd=exe.parent)
    def close():
        if process.poll() is None:
            subprocess.run([str(Path(os.environ["SystemRoot"])/"System32"/"taskkill.exe"),"/PID",str(process.pid),"/T","/F"],check=True,capture_output=True,timeout=15)
            process.wait(10)
    stack.callback(close)
    obs=OwnedOBS(process,password)
    obs.prepare()
    return obs

def main():
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    try:
        with disposable_root() as root, ExitStack() as stack:
            obs=start_obs(root,Path(sys.argv[1]).resolve(),stack)
            store=Store(root/"data"/"test.sqlite3");stack.callback(store.close)
            server=KiaraServer(("127.0.0.1",0),store,{"sources":[]})
            server.obs=obs
            serve(stack,server)
            assert server.obs_coordinator.manual(MANUAL)=="observed"
            lan=CITransport(root/"identity",server,host_ip())
            serve(stack,lan)
            code,reply=call(lan,"/ensaio/parear",{"pairing":lan.new_payload().split("|")[-1]})
            assert code==200 and reply["simulation"] is True
            token=reply["token"]
            assert call(lan,"/ensaio/obs",token=token)==(200,{"simulation":True,"obs":"manual"})
            assert call(lan,PREP,{"action":"obs_automatico"},token)[0]==404
            assert call(lan,"/api/state",token=token)[0]==404
            assert call(lan,"/ensaio/obs")[0]==403
            passed("DPAPI pinned TLS, exact scoped routes and local default denial")
            lan.set_control(True)
            def prepare(action):
                code,reply=call(lan,PREP,{"action":action},token)
                assert code==200 and reply["expires_in"]==30
                return {"action":action,"confirmation":reply["confirmation"]}
            p=prepare("ativar_emergencia")
            assert call(lan,CONF,{**p,"action":"obs_automatico"},token)[0]==409
            assert post(server,"/api/settings",{"key":"publishing","value":False})[0]==200
            assert call(lan,CONF,p,token)[0]==409 and not store.setting("hold")
            assert call(lan,CONF,p,token)[0]==409
            passed("actual native HTTP panel revision invalidates ticket; action bound and consumed")
            p=prepare("ativar_emergencia")
            assert call(lan,CONF,p,token)==(200,{"status":"verificado"})
            assert store.setting("hold") and obs.status()["scene"]==MANUAL
            assert call(lan,CONF,p,token)[0]==409
            passed("native emergency readback, manual priority, replay refused")
            p=prepare("obs_automatico")
            assert call(lan,CONF,p,token)==(200,{"status":"verificado"})
            assert obs.status()["scene"]==AUTO and store.setting("hold")
            assert call(lan,"/ensaio/obs",token=token)==(200,{"simulation":True,"obs":"automatico"})
            passed("native automatic scene verified on real OBS without clearing emergency")
            assert post(server,"/api/obs/scene",{"name":MANUAL})[0]==200
            p=prepare("obs_automatico")
            with patch.object(obs,"scene",return_value=None) as mock:
                assert call(lan,CONF,p,token)==(503,{"status":"incerto"})
                assert call(lan,CONF,p,token)[0]==409
                assert mock.call_count==1
            assert server.obs_manual_scene==MANUAL and obs.status()["scene"]==MANUAL
            passed("false acknowledgment stays uncertain; manual ownership restored, no retry")
            p=prepare("obs_automatico")
            lan.set_control(False);lan.set_control(True)
            assert call(lan,CONF,p,token)[0]==409
            lan.revoke()
            assert call(lan,"/ensaio/obs",token=token)[0]==403
            assert call(lan,PREP,{"action":"obs_automatico"},token)[0]==403
            passed("gate change invalidates tickets and durable revocation denies access")
            ws=obs._connect()
            try:require_inactive(obs,ws)
            finally:obs._close(ws)
            passed("owned real OBS outputs inactive; no installed data or port 8790")
    finally:
        Path("native-tls-report.json").write_text(json.dumps({"checks_passed":checks,"total_expected":7,"windows_dpapi":True,"real_obs_isolated":True,"production":False,"android_recompiled":False},indent=2))
if __name__=="__main__":main()
