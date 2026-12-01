"""Windows CI only: persistent LAN TLS / real DPAPI / disposable Kiara / real OBS.
No Android emulator in this Windows test; reference HTTPS client with cert pin.
No production listener or actual broadcast.
"""
import datetime as dt
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import time
from contextlib import contextmanager
from cryptography import x509
from guarded_lan import GuardedLanLab
from pairing_lan import Simulation, local_ip
from native_tls_lab import PREP, CONF
from emergency import EmergencyAdapter
from test011_android_obs import IntegratedHandler
from test011_isolated_tls_obs import FixtureAdapter, FixtureControl
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator
from test054416_real_obs import GuardedOBS, prepare_isolated_obs, require_inactive, MANUAL, AUTO

class WindowsLan(GuardedLanLab):
    def __init__(self, root, fixture, coordinator, host):
        if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("KIARA_OBS_ISOLATED_CI")!="1":
            raise RuntimeError("Windows isolated CI only")
        adapter=FixtureAdapter(fixture, coordinator)
        super().__init__(root, Simulation(), host) # real Windows DPAPI, no substitute
        self.sim=adapter
        self.control_enabled=False
        self.control=FixtureControl(self,adapter)
        self.RequestHandlerClass=IntegratedHandler
    def set_control(self, enabled):
        if type(enabled) is not bool:raise ValueError("boolean required")
        with self.lock:
            self.control.clear()
            self.control_enabled=enabled
    def revoke(self):
        with self.lock:
            self.set_control(False)
            super().revoke()

def host_ip():
    for item in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET,socket.SOCK_STREAM):
        try:return local_ip(item[4][0])
        except ValueError:pass
    raise RuntimeError("private runner IP unavailable")

@contextmanager
def serving(root,fx,coord,host):
    server=WindowsLan(root,fx,coord,host)
    t=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.05},daemon=True)
    t.start()
    try:yield server
    finally:
        server.shutdown()
        server.server_close()
        t.join(8)
        assert not t.is_alive()

def call(server,path,body=None,token=None,pin=None):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname=False
    ctx.verify_mode=ssl.CERT_NONE
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    c=http.client.HTTPSConnection(server.host,server.server_port,context=ctx,timeout=12)
    try:
        c.connect()
        peer=c.sock.getpeercert(binary_form=True)
        assert hmac.compare_digest(hashlib.sha256(peer).hexdigest(),pin or server.fingerprint),"pin mismatch"
        cert=x509.load_der_x509_certificate(peer)
        assert cert.not_valid_before_utc<=dt.datetime.now(dt.timezone.utc)<=cert.not_valid_after_utc
        headers={}
        if token:headers["Authorization"]="Bearer "+token
        if body is not None:headers["Content-Type"]="application/json"
        c.request("GET" if body is None else "POST",path,body=None if body is None else json.dumps(body),headers=headers)
        r=c.getresponse()
        return r.status,json.loads(r.read(8192))
    finally:c.close()

def main():
    checks=[]
    def passed(name):
        checks.append(name);print("PASS:",name,flush=True)
    def prepare(s,token,action="ativar_emergencia"):
        code,reply=call(s,PREP,{"action":action},token)
        assert code==200 and reply["expires_in"]==30
        return {"action":action,"confirmation":reply["confirmation"]}
    try:
        with tempfile.TemporaryDirectory(prefix="kiara-windows-obs-") as tmp:
            root=Path(tmp)
            host=host_ip()
            raw=prepare_isolated_obs()
            fx=LocalFixture()
            try:
                fx.server.obs=GuardedOBS()
                coord=ObsCoordinator(fx)
                fx.server.obs_coordinator=coord
                worker=threading.Thread(target=fx.server._sync_scenes,daemon=True)
                worker.start()
                try:
                    with serving(root,fx,coord,host) as s:
                        payload=s.new_payload()
                        pin=s.fingerprint
                        code=payload.split("|")[-1]
                        try:call(s,"/ensaio/parear",{"pairing":code},pin="0"*64)
                        except AssertionError as exc:assert str(exc)=="pin mismatch"
                        else:raise AssertionError("incorrect pin accepted")
                        status,reply=call(s,"/ensaio/parear",{"pairing":code})
                        assert status==200
                        token=reply["token"]
                        assert call(s,"/ensaio/parear",{"pairing":code})[0]!=200
                        assert call(s,"/ensaio/estado",token=token)[0]==200
                        assert call(s,PREP,{"action":"ativar_emergencia"},token)[0]==404
                        passed("pinned LAN pairing and default deny with DPAPI")
                        identity=(root/"identity.dpapi").read_bytes()
                        assert token.encode() not in identity
                        try:
                            other=WindowsLan(root,fx,coord,host)
                        except OSError:pass
                        else:
                            other.server_close()
                            raise AssertionError("duplicate identity lease")
                        passed("exclusive identity lease and encrypted state")
                    with serving(root,fx,coord,host) as s:
                        assert s.fingerprint==pin and (root/"identity.dpapi").read_bytes()==identity
                        assert call(s,"/ensaio/estado",token=token)[0]==200
                        assert call(s,PREP,{"action":"ativar_emergencia"},token)[0]==404
                        passed("server restart preserves authorization but closes gate")
                        assert coord.manual(MANUAL)=="observed"
                        s.set_control(True)
                        p=prepare(s,token)
                        assert call(s,CONF,p,token)==(200,{"status":"verificado"})
                        assert EmergencyAdapter.observed(fx.state())
                        assert call(s,CONF,p,token)[0]==409
                        assert s.sim.backend.calls==1
                        time.sleep(2.2)
                        assert raw.request("GetSceneList")["currentProgramSceneName"]==MANUAL
                        passed("verified emergency, one-time ticket, manual OBS priority")
                        p=prepare(s,token,"obs_automatico")
                        assert call(s,CONF,p,token)==(200,{"status":"verificado"})
                        assert raw.request("GetSceneList")["currentProgramSceneName"]==AUTO
                        assert call(s,CONF,p,token)[0]==409
                        passed("explicit resume changes actual OBS scene")
                        fx.store.set_setting("hold",False)
                        p=prepare(s,token)
                        s.sim.backend.before_apply=lambda:fx.store.set_setting("publishing",not fx.store.setting("publishing"))
                        assert call(s,CONF,p,token)==(503,{"status":"incerto"})
                        assert call(s,CONF,p,token)[0]==409
                        assert not s.sim.hold and s.sim.backend.calls==3
                        passed("uncertain outcome does not replay")
                        s.revoke()
                        assert call(s,"/ensaio/estado",token=token)[0]==403
                    with serving(root,fx,coord,host) as s:
                        assert s.fingerprint==pin
                        assert call(s,"/ensaio/estado",token=token)[0]==403
                        passed("revocation survives restart")
                    ws=raw._connect()
                    try:require_inactive(raw,ws)
                    finally:raw._close(ws)
                    passed("all real OBS outputs inactive")
                finally:
                    fx.server.stop_event.set()
                    worker.join(10)
                    assert not worker.is_alive()
            finally:fx.close()
    finally:
        Path("windows011-obs-report.json").write_text(json.dumps({"checks_passed":checks,"total_expected":8,"windows_dpapi":True,"real_obs_isolated":True,"android":False,"physical_wifi":False,"production":False},indent=2))
if __name__=="__main__":main()
