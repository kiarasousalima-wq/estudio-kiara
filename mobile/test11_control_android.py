"""Exact 0.11 candidate against the original isolated control server.
Emulator host alias relayed at TCP level, no TLS termination or HTTP rewriting.
Linux CI, not a physical phone/Windows test; all credentials disposable.
"""
import hashlib,json,re,select,socket,socketserver,sys,tempfile,threading,time
from pathlib import Path
import test10_lan_android as ui
from test04_emulator import adb,wait_text,tap_text
from control_lan_ensaio import ControlLanLab
from pairing_lan import Simulation
from test_persistent_tls import TestProtector

PKG="br.com.kiara.mobile.controltest"
HOST="10.0.2.2";PORT=18795
ui.PKG=PKG;ui.ACT=PKG+"/br.com.kiara.mobile.MainActivity"

class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.create_connection((HOST,PORT),timeout=5) as target:
            peers=[self.request,target]
            while True:
                ready,_,_=select.select(peers,[],[],8)
                if not ready:return
                for src in ready:
                    data=src.recv(16384)
                    if not data:return
                    (target if src is self.request else self.request).sendall(data)
class RelayServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

def dialog(positive):
    tap_text("Simular emergência")
    tree=wait_text("Somente simulação")
    resource="android:id/button1" if positive else "android:id/button2"
    buttons=[n for n in tree.iter("node") if n.get("resource-id")==resource]
    assert len(buttons)==1,"confirmation dialog button"
    x,y,X,Y=map(int,re.findall(r"\d+",buttons[0].get("bounds","")))
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))

def main():
    apk=Path(sys.argv[1])
    expected=sys.argv[2]
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==expected,"APK mismatch"
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        sim=Simulation();server=ControlLanLab(Path(tmp),sim,HOST,protector=TestProtector())
        relay=RelayServer(("127.0.0.1",PORT),Relay)
        for service in (server,relay):
            threading.Thread(target=service.serve_forever,kwargs={"poll_interval":.05},daemon=True).start()
        try:
            adb("install","-r",str(apk));adb("shell","svc","wifi","enable")
            ui.lab();passed("native control screen")
            ui.enter(server.new_payload())
            wait_text("Pareamento salvo.");passed("original server pairing")
            dialog(False);time.sleep(.5);assert sim.calls==0
            passed("cancel sends no command")
            dialog(True);wait_text("Controle simulado desabilitado no computador.")
            assert sim.calls==0;passed("default local gate")
            server.set_control(True)
            dialog(True);wait_text("Emergência simulada verificada.")
            assert sim.hold and sim.calls==1;passed("command verified against original simulation")
            dialog(True);wait_text("Emergência simulada já ativa.")
            assert sim.calls==1;passed("already active no repeated command")
            adb("shell","am","force-stop",PKG);ui.lab()
            wait_text("Autorização local salva.");tap_text("Consultar ensaio")
            wait_text("Ensaio conectado • emergência simulada ativa")
            assert sim.calls==1;passed("persistent authorization and readback")
            with server.lock:sim.hold=False;sim.uncertain=True
            dialog(True);wait_text("Resultado incerto.")
            time.sleep(6);assert sim.calls==2 and not sim.hold
            passed("uncertain outcome never retried")
            server.revoke()
            dialog(True);wait_text("Ensaio não confirmado")
            assert sim.calls==2;passed("revocation blocks commands")
        finally:
            Path("mobile11-test-report.json").write_text(json.dumps({"apk_sha256":expected,"checks_passed":checks,"total_expected":9,"original_simulated_server":True,"physical_wifi":False,"windows":False,"production":False},indent=2))
            adb("shell","am","force-stop",PKG)
            relay.shutdown();relay.server_close()
            server.shutdown();server.server_close()

if __name__=="__main__":main()
