"""Operational Android UI against actual candidate routes and backend.
Linux-only fixture substitutes OS protection and OBS device; Windows CI tests
the unmodified DPAPI transport against real isolated OBS separately.
"""
import hashlib,json,os,re,secrets,shlex,sys,tempfile,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store
from kiara3.mobile_control import NativeBackend,NativeControl
from kiara3.mobile_lan import OperationalLan,Handler,PORT
from kiara3.mobile_identity import State,StateLease
from test04_emulator import adb,wait_text,tap_text,snapshot
from test_native_obs_coordinator import FakeOBS
from test_persistent_tls import TestProtector
PKG="br.com.kiara.mobile.operacional"
HOST="10.0.2.2"
class EmulatorPeer(OperationalLan):
    def __init__(self,root,server):
        assert os.environ.get("GITHUB_ACTIONS")=="true" and os.name!="nt"
        self.host=HOST;self.lock=threading.RLock();self.slots=threading.BoundedSemaphore(8)
        self.backend=NativeBackend(server)
        self.control=NativeControl(self.backend,self.authorized)
        self.lease=StateLease(root);self.marker=root/"revocation.pending"
        self.revocation_fault=False;self.closing=False
        self.store=State(root,TestProtector())
        self.digest=None;self.pairing=None;self.pair_deadline=0
        self.context,self.fingerprint=self.store.context()
        self.pairs=0
        ThreadingHTTPServer.__init__(self,("127.0.0.1",PORT),Handler)
    def server_bind(self):ThreadingHTTPServer.server_bind(self)
    def verify_request(self,request,addr):return addr[0]=="127.0.0.1"
    def pair(self,code):
        self.pairs+=1
        return super().pair(code)
def screen():
    adb("shell","am","start","-W","-n",PKG+"/br.com.kiara.mobile.MainActivity")
    tap_text("Configurar conexão")
    tap_text("Controle operacional • REAL")
    wait_text("KIARA • OPERAÇÃO REAL")
def enter(payload):
    tree=wait_text("KIARA • OPERAÇÃO REAL")
    nodes=[n for n in tree.iter("node") if n.get("class")=="android.widget.EditText"]
    assert len(nodes)==1
    x,y,X,Y=map(int,re.findall(r"\d+",nodes[0].get("bounds","")))
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
    adb("shell","input","keycombination","KEYCODE_CTRL_LEFT","KEYCODE_A")
    adb("shell","input","keyevent","KEYCODE_DEL")
    for part in re.findall(r"[^|]{1,6}|\|",payload):
        if part=="|":adb("shell","input","keycombination","KEYCODE_SHIFT_LEFT","KEYCODE_BACKSLASH")
        else:adb("shell","input text "+shlex.quote(part))
        time.sleep(.25)
    nodes=[n for n in snapshot().iter("node") if n.get("class")=="android.widget.EditText"]
    assert len(nodes)==1 and len(nodes[0].get("text",""))==len(payload)
    adb("shell","input","keyevent","KEYCODE_BACK")
    tap_text("Parear uma vez")
def dialog(button,title,positive):
    tap_text(button);tree=wait_text(title)
    resource="android:id/button1" if positive else "android:id/button2"
    nodes=[n for n in tree.iter("node") if n.get("resource-id")==resource]
    assert len(nodes)==1
    x,y,X,Y=map(int,re.findall(r"\d+",nodes[0].get("bounds","")))
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
def emergency(yes):dialog("Ativar emergência real","CONFIRMAR OPERAÇÃO REAL",yes)
def resume(yes):dialog("Retomar automático","CONFIRMAR RETOMADA REAL",yes)
def main():
    apk=Path(sys.argv[1]);expected=sys.argv[2]
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==expected
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);store=Store(root/"test.sqlite3")
            server=KiaraServer(("127.0.0.1",0),store,{"sources":[]})
            obs=FakeOBS();server.obs=obs
            assert server.obs_coordinator.manual("Manual")=="observed"
            lan=EmulatorPeer(root/"identity",server)
            t=threading.Thread(target=lan.serve_forever,daemon=True);t.start()
            try:
                adb("install","-r",str(apk));adb("shell","svc","wifi","enable")
                screen()
                payload=lan.new_payload()
                enter(payload.replace("KIARA2","KIARA1",1))
                wait_text("Use o código operacional KIARA2")
                assert lan.pairs==0
                passed("old pairing prefix rejected locally")
                enter(payload)
                wait_text("Pareamento operacional salvo.")
                assert lan.pairs==1
                tap_text("Consultar estado real");wait_text("Operação conectada")
                passed("real mode pairing and authenticated read")
                emergency(False);time.sleep(.4);assert not store.setting("hold")
                emergency(True);wait_text("Controle operacional desabilitado")
                assert not store.setting("hold")
                passed("explicit real confirmation, cancel and default denial")
                lan.set_control(True)
                emergency(True);wait_text("Emergência real verificada.")
                assert store.setting("hold") and obs.current=="Manual"
                resume(True);wait_text("OBS principal automático verificado.")
                assert store.setting("hold") and obs.current=="Auto"
                passed("actual native backend actions and readback, simulated OBS")
                before=list(obs.calls)
                resume(True);wait_text("OBS principal já automático.")
                assert obs.calls==before
                adb("shell","am","force-stop",PKG);screen()
                wait_text("Autorização local salva.")
                tap_text("Consultar estado real");wait_text("Operação conectada")
                passed("no repeated command and separate stored authorization")
                lan.revoke();tap_text("Consultar estado real");wait_text("Operação não confirmada.")
                passed("revocation denies existing credential")
            finally:
                adb("shell","am","force-stop",PKG)
                lan.shutdown();lan.server_close();t.join(5)
                server.server_close();store.close()
    finally:
        Path("operational-android-report.json").write_text(json.dumps({"apk_sha256":expected,"checks_passed":checks,"expected":6,"android_emulator":True,"obs_simulated":True,"dpapi_simulated":True,"production":False},indent=2))
if __name__=="__main__":main()
