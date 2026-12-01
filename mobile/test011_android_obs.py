"""Exact APK 0.11 -> pinned LAN TLS -> disposable Kiara -> real isolated OBS.
CI only. The original 0.11 simulation server and APK are not modified.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from guarded_lan import GuardedLanLab
from pairing_lan import LanHandler, Simulation
from native_tls_lab import Handler, PREP, CONF
from emergency import EmergencyAdapter
from test_persistent_tls import TestProtector
from test011_isolated_tls_obs import FixtureAdapter, FixtureControl
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator
from test054416_real_obs import GuardedOBS, prepare_isolated_obs, require_inactive, MANUAL, AUTO
from test11_control_android import RelayServer, Relay, dialog, HOST, PORT, PKG
import test10_lan_android as ui
from test04_emulator import adb, wait_text, tap_text

EXPECTED="97d5fef80003f3125c8b86ef9887e3d11c2196489deb3fb14691d17308c4d5f8"

class IntegratedHandler(LanHandler):
    def do_POST(self):
        if self.path in (PREP, CONF):
            return Handler.do_POST(self)
        return super().do_POST()

class IntegratedLan(GuardedLanLab):
    def __init__(self, root, fixture, coordinator):
        if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("KIARA_OBS_ISOLATED_CI") != "1":
            raise RuntimeError("isolated CI only")
        adapter=FixtureAdapter(fixture, coordinator)
        super().__init__(root, Simulation(), HOST, protector=TestProtector())
        self.sim=adapter
        self.control_enabled=False
        self.control=FixtureControl(self, adapter)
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

def await_scene(raw, expected):
    deadline=time.monotonic()+8
    while time.monotonic()<deadline:
        if raw.request("GetSceneList")["currentProgramSceneName"]==expected:return
        time.sleep(.15)
    raise AssertionError("OBS scene not observed")

def main():
    apk=Path(sys.argv[1])
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==EXPECTED,"exact APK mismatch"
    checks=[]
    def passed(name):
        checks.append(name)
        print("PASS:",name,flush=True)
    try:
        with ExitStack() as stack:
            tmp=stack.enter_context(tempfile.TemporaryDirectory(prefix="kiara-android-obs-"))
            raw=prepare_isolated_obs()
            fx=LocalFixture()
            stack.callback(fx.close)
            obs=GuardedOBS()
            obs.config["scene_map"]={p:MANUAL for p in ("espera","resultados","encerrada")}
            obs.config["scene_map"]["emergencia"]=AUTO
            fx.server.obs=obs
            coord=ObsCoordinator(fx)
            fx.server.obs_coordinator=coord
            server=IntegratedLan(Path(tmp),fx,coord)
            stack.callback(server.server_close)
            relay=RelayServer(("127.0.0.1",PORT),Relay)
            stack.callback(relay.server_close)
            for svc in (server,relay):
                thread=threading.Thread(target=svc.serve_forever,kwargs={"poll_interval":.05},daemon=True)
                thread.start()
                def stop(s=svc,t=thread):
                    s.shutdown();t.join(5)
                    assert not t.is_alive()
                stack.callback(stop)
            worker=threading.Thread(target=fx.server._sync_scenes,daemon=True)
            worker.start()
            def stop_worker():
                fx.server.stop_event.set();worker.join(10)
                assert not worker.is_alive()
            stack.callback(stop_worker)
            adb("install","-r",str(apk))
            stack.callback(adb,"shell","am","force-stop",PKG)
            adb("shell","svc","wifi","enable")
            ui.lab()
            ui.enter(server.new_payload())
            wait_text("Pareamento salvo.")
            passed("exact APK and original LAN pairing")
            dialog(False);time.sleep(.5)
            assert server.sim.backend.calls==0 and not server.sim.hold
            dialog(True);wait_text("Controle simulado desabilitado no computador.")
            assert server.sim.backend.calls==0
            passed("cancel and local default deny")
            server.set_control(True)
            await_scene(raw,MANUAL)
            dialog(True);wait_text("Emergência simulada verificada.")
            assert EmergencyAdapter.observed(fx.state()) and server.sim.backend.calls==1
            await_scene(raw,AUTO)
            passed("Android emergency observed in Kiara and real OBS scene")
            dialog(True);wait_text("Emergência simulada já ativa.")
            assert server.sim.backend.calls==1
            passed("already active no repeated command")
            adb("shell","am","force-stop",PKG);ui.lab()
            wait_text("Autorização local salva.");tap_text("Consultar ensaio")
            wait_text("Ensaio conectado • emergência simulada ativa")
            passed("persistent Android authorization")
            assert coord.manual(MANUAL)=="observed"
            fx.store.set_setting("hold",False)
            dialog(True);wait_text("Emergência simulada verificada.")
            assert EmergencyAdapter.observed(fx.state())
            time.sleep(2.2)
            assert raw.request("GetSceneList")["currentProgramSceneName"]==MANUAL
            assert fx.server.obs_manual_scene==MANUAL and server.sim.backend.calls==2
            passed("manual OBS ownership preserved")
            fx.store.set_setting("hold",False)
            server.sim.backend.before_apply=lambda:fx.store.set_setting("publishing",not fx.store.setting("publishing"))
            dialog(True);wait_text("Resultado incerto.")
            time.sleep(6)
            assert server.sim.backend.calls==3 and not server.sim.hold
            passed("uncertain command never repeated")
            server.revoke()
            dialog(True);wait_text("Ensaio não confirmado")
            assert server.sim.backend.calls==3
            ws=raw._connect()
            try:require_inactive(raw,ws)
            finally:raw._close(ws)
            passed("revocation and all OBS outputs inactive")
    finally:
        Path("android011-obs-report.json").write_text(json.dumps({
            "apk_sha256":EXPECTED,"checks_passed":checks,"total_expected":8,
            "android_emulator":True,"real_obs_isolated":True,"physical_wifi":False,
            "windows":False,"production":False},indent=2))
if __name__=="__main__":main()
