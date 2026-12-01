"""Run packaged 0.12 Windows homologation server with real portable OBS and DPAPI."""
import json
import os
from pathlib import Path
import tempfile
import sys
from isolated_candidate import Candidate
from lan_homologation012 import run_server
from test011_windows_obs import call,host_ip
from native_tls_lab import PREP,CONF
from test054416_real_obs import MANUAL,AUTO,require_inactive
from emergency import EmergencyAdapter

def main():
    assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    def prepare(s,token,action):
        code,reply=call(s,PREP,{"action":action},token)
        assert code==200 and reply["expires_in"]==30
        return {"action":action,"confirmation":reply["confirmation"]}
    try:
        with tempfile.TemporaryDirectory(prefix="kiara-package012-") as tmp:
            root=Path(tmp);host=host_ip()
            c=Candidate(root,Path(sys.argv[1]).resolve())
            try:
                with run_server(root/"identity",c,host) as s:
                    pin=s.fingerprint
                    code,reply=call(s,"/ensaio/parear",{"pairing":s.new_payload().split("|")[-1]})
                    assert code==200
                    token=reply["token"]
                    assert call(s,"/ensaio/obs")[0]==403
                    assert call(s,"/ensaio/obs",token=token)==(200,{"simulation":True,"obs":"manual"})
                    assert call(s,PREP,{"action":"obs_automatico"},token)[0]==404
                    passed("packaged authenticated OBS read and closed default gate")
                    s.set_control(True)
                    emergency=prepare(s,token,"ativar_emergencia")
                    assert call(s,CONF,emergency,token)==(200,{"status":"verificado"})
                    assert EmergencyAdapter.observed(c.fx.state())
                    assert c.obs.status()["scene"]==MANUAL
                    assert call(s,CONF,emergency,token)[0]==409
                    passed("packaged emergency, manual priority and replay denial")
                    resume=prepare(s,token,"obs_automatico")
                    assert call(s,CONF,resume,token)==(200,{"status":"verificado"})
                    assert call(s,"/ensaio/obs",token=token)==(200,{"simulation":True,"obs":"automatico"})
                    assert c.obs.status()["scene"]==AUTO
                    assert c.fx.store.setting("hold") is True
                    passed("packaged real OBS readback and emergency preserved")
                    assert c.coordinator.manual(MANUAL)=="observed"
                    resume=prepare(s,token,"obs_automatico")
                    assert c.coordinator.manual(MANUAL)=="observed"
                    assert call(s,CONF,resume,token)[0]==409
                    assert c.obs.status()["scene"]==MANUAL
                    passed("new manual revision cancels pending resume")
                with run_server(root/"identity",c,host) as s:
                    assert s.fingerprint==pin
                    assert call(s,"/ensaio/obs",token=token)[0]==200
                    assert call(s,PREP,{"action":"obs_automatico"},token)[0]==404
                    s.revoke()
                    assert call(s,"/ensaio/obs",token=token)[0]==403
                with run_server(root/"identity",c,host) as s:
                    assert call(s,"/ensaio/obs",token=token)[0]==403
                    passed("persistent DPAPI, closed gate and durable revocation")
                ws=c.obs._connect()
                try:require_inactive(c.obs,ws)
                finally:c.obs._close(ws)
                passed("owned portable OBS all outputs inactive")
            finally:c.close()
            assert c.process.poll() is not None
            passed("owned OBS process terminated")
    finally:
        Path("windows012-package-report.json").write_text(json.dumps({"checks_passed":checks,"total_expected":7,"windows_dpapi":True,"real_obs_isolated":True,"android_physical":False,"production":False},indent=2))
if __name__=="__main__":main()
