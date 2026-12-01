"""Test actual operational transport in Windows CI with disposable database/OBS.
No lab transport in the application and no installed configuration touched.
"""
import hashlib,http.client,json,os,ssl,sys,tempfile
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store
from kiara3.mobile_lan import MobileService,PORT,PAIR,STATE,OBS,PREP_REAL,CONF_REAL
from test_native_tls_candidate import start_obs,serve,post
from test011_windows_obs import host_ip
from test054416_real_obs import MANUAL,AUTO,require_inactive
from lan_homologation012 import disposable_root

def call(lan,path,body=None,token=None):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    c=http.client.HTTPSConnection(lan.host,PORT,context=ctx,timeout=12)
    try:
        c.connect()
        assert hashlib.sha256(c.sock.getpeercert(binary_form=True)).hexdigest()==lan.fingerprint
        h={"Content-Type":"application/json"} if body is not None else {}
        if token:h["Authorization"]="Bearer "+token
        c.request("POST" if body is not None else "GET",path,json.dumps(body) if body is not None else None,h)
        r=c.getresponse();return r.status,json.loads(r.read())
    finally:c.close()
def main():
    assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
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
            state=root/"operational";host=host_ip()
            service=MobileService(server,host,state);stack.callback(service.close)
            lan=service.lan
            assert not lan.control.enabled
            code=lan.new_payload().split("|")
            assert code[:3]==["KIARA2",host,str(PORT)]
            assert call(lan,"/ensaio/parear",{"pairing":code[-1]})[0]==404
            assert call(lan,STATE)[0]==403
            result=call(lan,PAIR,{"pairing":code[-1]})
            assert result[0]==200 and result[1]["simulation"] is False
            token=result[1]["token"]
            assert call(lan,PAIR,{"pairing":code[-1]})[0]==403
            assert call(lan,STATE,token=token)==(200,{"simulation":False,"hold":False})
            assert call(lan,OBS,token=token)==(200,{"simulation":False,"obs":"manual"})
            assert call(lan,PREP_REAL,{"action":"obs_automatico"},token)[0]==404
            for path in ("/api/state","/painel","/ensaio/obs","/api/controle/preparar"):
                assert call(lan,path,token=token)[0]==404
            passed("separate real mode, pinned TLS, narrow routes and closed gate")
            pin=lan.fingerprint
            lan.set_control(True)
            def prep(action):
                status,r=call(lan,PREP_REAL,{"action":action},token)
                assert status==200 and r["expires_in"]==30
                return {"action":action,"confirmation":r["confirmation"]}
            p=prep("ativar_emergencia")
            assert post(server,"/api/settings",{"key":"publishing","value":False})[0]==200
            assert call(lan,CONF_REAL,p,token)[0]==409 and not store.setting("hold")
            passed("local HTTP change invalidates ticket")
            p=prep("ativar_emergencia")
            assert call(lan,CONF_REAL,p,token)==(200,{"status":"verificado"})
            assert store.setting("hold") and obs.status()["scene"]==MANUAL
            assert call(lan,CONF_REAL,p,token)[0]==409
            p=prep("obs_automatico")
            assert call(lan,CONF_REAL,p,token)==(200,{"status":"verificado"})
            assert store.setting("hold") and obs.status()["scene"]==AUTO
            passed("actual candidate emergency and real OBS resume verified")
            assert post(server,"/api/obs/scene",{"name":MANUAL})[0]==200
            p=prep("obs_automatico")
            original=obs.scene
            def change_during_command(name):
                original(name)
                store.set_setting("publishing",False)
            with patch.object(obs,"scene",side_effect=change_during_command) as mock:
                assert call(lan,CONF_REAL,p,token)==(503,{"status":"incerto"})
                assert mock.call_count==1
                assert call(lan,CONF_REAL,p,token)[0]==409
            assert server.obs_manual_scene==MANUAL
            passed("direct Store change during OBS command returns uncertain, no replay")
            service.close()
            assert not service.thread.is_alive()
            service=MobileService(server,host,state);stack.callback(service.close)
            lan=service.lan
            assert lan.fingerprint==pin and not lan.control.enabled
            assert call(lan,STATE,token=token)[0]==200
            assert call(lan,PREP_REAL,{"action":"obs_automatico"},token)[0]==404
            lan.revoke()
            assert call(lan,STATE,token=token)[0]==403
            service.close()
            service=MobileService(server,host,state);stack.callback(service.close)
            lan=service.lan
            assert call(lan,STATE,token=token)[0]==403
            passed("service lifecycle, persistent DPAPI, disabled on restart and durable revocation")
            ws=obs._connect()
            try:require_inactive(obs,ws)
            finally:obs._close(ws)
            passed("isolated OBS outputs inactive, no real installation touched")
    finally:Path("operational-windows-report.json").write_text(json.dumps({"checks_passed":checks,"expected":6,"physical":False,"production":False},indent=2))
if __name__=="__main__":main()
