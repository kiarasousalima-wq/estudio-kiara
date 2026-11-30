import hashlib, json, re, subprocess, sys, threading, time
import xml.etree.ElementTree as ET
from pathlib import Path
from controle_http import Lab, create_server
from test054_desktop import LocalFixture
from test0542_integrated import FixtureBackend

PKG="br.com.kiara.mobile.controllab"
SHA="5a7c135a08d99726f622fef6f43e9520cec06f15868dc56f5097743219f513a9"
checks=[]
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True,stderr=subprocess.STDOUT,timeout=40)
def tree():
    adb("shell","uiautomator","dump","/sdcard/kiara_lab.xml")
    xml=adb("shell","cat","/sdcard/kiara_lab.xml")
    return ET.fromstring(xml[xml.index("<?xml"):])
def matches(n, text, enabled=None, clickable=None, resource=None):
    actual=n.get("text","").strip().casefold()
    wanted=text.strip().casefold()
    if resource is not None:
        match=n.get("resource-id")==resource and actual==wanted
    else:
        match=actual==wanted or (len(wanted)>12 and actual.startswith(wanted))
    return match and (enabled is None or n.get("enabled")==str(enabled).lower()) and (clickable is None or n.get("clickable")==str(clickable).lower())
def wait(text, enabled=None, timeout=35, clickable=None, resource=None):
    end=time.monotonic()+timeout
    observed=[]
    while time.monotonic()<end:
        try:
            nodes=list(tree().iter("node"))
            # Only print resource identifiers and metadata, never user input or secret text.
            observed=[(n.get("resource-id"),n.get("class"),n.get("enabled"),n.get("clickable")) for n in nodes if n.get("class") in ("android.widget.Button","android.widget.TextView")]
            for n in nodes:
                if matches(n,text,enabled,clickable,resource):
                    return n
        except (ValueError,ET.ParseError,subprocess.SubprocessError): pass
        time.sleep(.5)
    raise AssertionError("Interface não mostrou: "+text+"; IDs/classes observados: "+repr(observed))
def tap_node(n):
    x,y,X,Y=map(int,re.findall(r"\d+",n.get("bounds","")))
    adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
def tap(text): tap_node(wait(text,True,clickable=True))
def dialog_button(text, positive):
    tap_node(wait(text,True,clickable=True,resource="android:id/button1" if positive else "android:id/button2"))
def passed(name):
    checks.append(name);print("PASS:",name,flush=True)
def state():
    with lab.lock: return lab.backend.state(),lab.backend.calls
def fill_key(value):
    n=next(n for n in tree().iter("node") if n.get("class")=="android.widget.EditText")
    tap_node(n)
    adb("shell","input","keyevent","KEYCODE_MOVE_END")
    for _ in range(48): adb("shell","input","keyevent","KEYCODE_DEL")
    # random ephemeral test key only, never emitted to log
    subprocess.run(["adb","shell","input","text",value],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=10)
    if "mInputShown=true" in adb("shell","dumpsys","input_method"):
        adb("shell","input","keyevent","4")
def consult():
    tap("Consultar estado do ensaio")
    wait("Laboratório autorizado.")
    wait("Simular ativação de emergência",True)
def main():
    apk=Path(sys.argv[1])
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==SHA
    adb("install","-r",str(apk));passed("APK original instalado")
    adb("reverse","tcp:18792","tcp:"+str(server.server_port))
    adb("shell","am","start","-W","-n",PKG+"/br.com.kiara.mobile.MainActivity")
    tap("Central administrativa • ENSAIO")
    wait("CENTRAL KIARA • ENSAIO")
    wait("Simular ativação de emergência",False);passed("controle bloqueado inicialmente")
    fill_key("x"*43)
    tap("Consultar estado do ensaio")
    wait("Laboratório indisponível ou acesso negado.")
    wait("Simular ativação de emergência",False)
    assert state()[1]==0;passed("credencial incorreta bloqueada")
    fill_key(lab.secret)
    consult();passed("autenticação válida")
    tap("Simular ativação de emergência")
    wait("Confirmar simulação");dialog_button("Cancelar",False)
    wait("Simulação cancelada.")
    assert state()[1]==0 and not state()[0]["hold"] and not fx.store.setting("hold");passed("cancelamento sem mutação no SQLite de ensaio")
    tap("Simular ativação de emergência")
    dialog_button("Confirmar simulação",True)
    wait("Simulação verificada.")
    wait("Simular ativação de emergência",False)
    assert state()[0]["hold"] and state()[1]==1 and fx.store.setting("hold");passed("emergência confirmada no servidor original e SQLite temporário")
    # Reset the temporary fixture explicitly, not through an app command.
    with lab.lock:
        fx.store.set_setting("hold",False)
        lab.backend.fault="simulated_sync"
    consult()
    tap("Simular OBS automático")
    dialog_button("Confirmar simulação",True)
    wait("Simulação verificada.")
    assert state()[0]["obs"]=="automatico" and state()[1]==2 and fx.server.obs_manual_scene is None;passed("OBS automático com estado observado no servidor original e OBS simulado")
    consult()
    tap("Simular ativação de emergência")
    wait("Confirmar simulação")
    with lab.lock:lab.backend.fault="lost_reply"
    dialog_button("Confirmar simulação",True)
    wait("Resultado não confirmado.")
    wait("Simular ativação de emergência",False)
    time.sleep(4)
    assert state()[1]==3 and fx.store.setting("hold");passed("resposta incerta sem reenvio, mutação observada no SQLite de ensaio")
    with lab.lock:lab.backend.fault=None
    consult();passed("nova consulta após falha")
    tap("Voltar ao painel")
    tap("Central administrativa • ENSAIO")
    wait("Simular ativação de emergência",False)
    assert state()[1]==3;passed("chave e autorização limpas ao sair")
fx=LocalFixture()
fx.server.obs_manual_scene="Manual"
lab=Lab(True)
lab.backend=FixtureBackend(fx)
server=create_server(lab)
# Preserve the exact original handler and Host validation, but use the APK's fixed port.
from http.server import ThreadingHTTPServer
handler=server.RequestHandlerClass
server.server_close()
server=ThreadingHTTPServer(('127.0.0.1',18792),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
try: main()
finally:
    Path("control0543-report.json").write_text(json.dumps({"apk_sha256":SHA,"desktop_commit":"9cc2940e4b48429b06a94dacdff42a93aff330f8","passed":checks,"expected":10,"simulation":True,"original_desktop_http":True,"temporary_sqlite":True,"real_obs":False,"real_wifi":False},ensure_ascii=False,indent=2))
    try:adb("reverse","--remove","tcp:18792")
    except Exception:pass
    server.shutdown();server.server_close();fx.close()
