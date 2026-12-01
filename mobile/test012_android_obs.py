"""0.12 Android lab: explicit automatic OBS resume, independent readback.
Reuses the exact isolated integration from 0.11; no production connection.
"""
import hashlib,json,sys,time,threading,tempfile,re
from contextlib import ExitStack
from pathlib import Path
from test011_android_obs import IntegratedLan,IntegratedHandler,await_scene
from test11_control_android import RelayServer,Relay,HOST,PORT,dialog
import test10_lan_android as ui
from test04_emulator import adb,tap_text,wait_text
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator
from test054416_real_obs import GuardedOBS,prepare_isolated_obs,require_inactive,MANUAL,AUTO
from verificacao import avaliar_obs_auto
from emergency import EmergencyAdapter

PKG="br.com.kiara.mobile.obscontroltest"
ui.PKG=PKG
ui.ACT=PKG+"/br.com.kiara.mobile.MainActivity"

class ObsReadHandler(IntegratedHandler):
    def do_GET(self):
        if self.path!="/ensaio/obs":return super().do_GET()
        if not self.valid() or self.headers.get_all("Content-Length") not in (None,["0"]):
            return self.reply(403,{"error":"transporte"})
        with self.server.lock:
            token=self.token()
            if not token or not self.server.authorized(token):
                return self.reply(403,{"error":"acesso"})
            backend=self.server.sim.backend
            rev,_,manual=backend.snapshot()
            mode="incerto"
            if manual is not None:
                mode="manual"
            else:
                a=backend.fx.state()
                code,obs=backend.fx.request("GET","/api/obs")
                b=backend.fx.state()
                if backend.snapshot()[0]==rev and avaliar_obs_auto(a,obs,b,resposta_ok=code==200,amostras_novas=True)=="sincronizacao_observada":
                    mode="automatico"
            return self.reply(200,{"simulation":True,"obs":mode})

def resume(confirm):
    tap_text("Retomar automático")
    tree=wait_text("Retomada de ensaio")
    resource="android:id/button1" if confirm else "android:id/button2"
    buttons=[n for n in tree.iter("node") if n.get("resource-id")==resource]
    assert len(buttons)==1
    x,y,X,Y=map(int,re.findall(r"\d+",buttons[0].get("bounds","")))
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))

def main():
    apk=Path(sys.argv[1]);expected=sys.argv[2]
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==expected
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    try:
        with ExitStack() as stack:
            tmp=stack.enter_context(tempfile.TemporaryDirectory())
            raw=prepare_isolated_obs()
            fx=LocalFixture();stack.callback(fx.close)
            fx.server.obs=GuardedOBS()
            coord=ObsCoordinator(fx);fx.server.obs_coordinator=coord
            server=IntegratedLan(Path(tmp),fx,coord)
            server.RequestHandlerClass=ObsReadHandler
            stack.callback(server.server_close)
            relay=RelayServer(("127.0.0.1",PORT),Relay);stack.callback(relay.server_close)
            for svc in (server,relay):
                t=threading.Thread(target=svc.serve_forever,kwargs={"poll_interval":.05},daemon=True);t.start()
                def stop(s=svc,t=t):s.shutdown();t.join(5);assert not t.is_alive()
                stack.callback(stop)
            worker=threading.Thread(target=fx.server._sync_scenes,daemon=True);worker.start()
            def stop_worker():fx.server.stop_event.set();worker.join(10);assert not worker.is_alive()
            stack.callback(stop_worker)
            adb("install","-r",str(apk));stack.callback(adb,"shell","am","force-stop",PKG)
            adb("shell","svc","wifi","enable")
            ui.lab();ui.enter(server.new_payload());wait_text("Pareamento salvo.")
            passed("native 0.12 pairing")
            assert coord.manual(MANUAL)=="observed"
            resume(False);time.sleep(.5);assert server.sim.backend.calls==0
            resume(True);wait_text("Controle simulado desabilitado no computador.")
            assert server.sim.backend.calls==0
            passed("resume cancellation and default denial")
            server.set_control(True)
            dialog(True);wait_text("Emergência simulada verificada.")
            assert EmergencyAdapter.observed(fx.state()) and server.sim.backend.calls==1
            assert raw.request("GetSceneList")["currentProgramSceneName"]==MANUAL
            passed("emergency regression preserves manual OBS")
            resume(True);wait_text("OBS de ensaio automático verificado.")
            await_scene(raw,AUTO)
            assert coord.snapshot()[1] is None and fx.store.setting("hold") is True
            assert server.sim.backend.calls==2
            passed("resume observed on real OBS and emergency unchanged")
            resume(True);wait_text("OBS de ensaio já automático.")
            assert server.sim.backend.calls==2
            passed("already automatic sends no command")
            assert coord.manual(MANUAL)=="observed"
            server.sim.backend.before_apply=lambda:coord.manual(MANUAL)
            resume(True);wait_text("Resultado incerto.")
            time.sleep(6)
            assert server.sim.backend.calls==3 and coord.snapshot()[1]==MANUAL
            assert raw.request("GetSceneList")["currentProgramSceneName"]==MANUAL
            passed("manual interposition uncertain without replay")
            server.sim.backend.before_apply=None
            adb("shell","am","force-stop",PKG);ui.lab();wait_text("Autorização local salva.")
            resume(True);wait_text("OBS de ensaio automático verificado.")
            assert server.sim.backend.calls==4
            passed("stored authorization resumes after reopening")
            server.revoke()
            resume(True);wait_text("Ensaio não confirmado")
            assert server.sim.backend.calls==4
            ws=raw._connect()
            try:require_inactive(raw,ws)
            finally:raw._close(ws)
            passed("revocation and inactive real OBS outputs")
    finally:
        Path("android012-obs-report.json").write_text(json.dumps({"apk_sha256":expected,"checks_passed":checks,"total_expected":8,"android_emulator":True,"real_obs_isolated":True,"windows":False,"physical_wifi":False,"production":False},indent=2))
if __name__=="__main__":main()
