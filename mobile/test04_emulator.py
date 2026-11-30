#!/usr/bin/env python3
"""Read-only emulator smoke tests against a synthetic isolated HTTP server."""
import datetime as dt
import hashlib
import json
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

PKG = "br.com.kiara.mobile.character"
ACT = PKG + "/br.com.kiara.mobile.MainActivity"
EXPECTED = "ac6642a6b458669e21b7d4f7cee6e3d079a7c211341cdcb923f8c4962de200b8"
mode = "wait"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/state":
            self.send_error(404); return
        if mode == "offline":
            self.send_error(503); return
        tz = dt.timezone(dt.timedelta(hours=-3))
        now = dt.datetime.now(tz).replace(microsecond=0)
        next_event = {"game":"look", "label":"ENSAIO ISOLADO",
                      "draw_at":(now+dt.timedelta(minutes=25)).isoformat()}
        state = {"version":"4.2.1", "now":now.isoformat(), "hold":mode=="hold",
                 "presentation":{"phase":"emergencia" if mode=="hold" else "espera",
                                 "events":[], "next":None if mode=="hold" else next_event},
                 "historical_results":[], "coordinator":{"status":"ensaio"},
                 "backup":{"status":"ensaio"}, "obs_sync":{"status":"ensaio"}, "sources":[]}
        data=json.dumps(state).encode()
        self.send_response(200); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data))); self.end_headers()
        self.wfile.write(data)
    def log_message(self,*args): pass

def adb(*args):
    return subprocess.check_output(["adb",*args],text=True,stderr=subprocess.STDOUT,timeout=40)

def snapshot():
    adb("shell","uiautomator","dump","/sdcard/kiara_test.xml")
    data=adb("shell","cat","/sdcard/kiara_test.xml")
    return ET.fromstring(data[data.index("<?xml"):])

def wait_text(*expected, absent=(), seconds=45):
    end=time.monotonic()+seconds
    latest=[]
    while time.monotonic()<end:
        try:
            tree=snapshot()
            latest=[n.get("text","") for n in tree.iter("node")]
            if all(any(t in v for v in latest) for t in expected) and not any(t in v for t in absent for v in latest):
                return tree
        except (subprocess.SubprocessError, ValueError, ET.ParseError):
            pass
        time.sleep(1)
    raise AssertionError(f"Esperado={expected}; ausente={absent}; observado={latest}")

def tap_text(label):
    tree=wait_text(label)
    for n in tree.iter("node"):
        if n.get("text")==label:
            nums=list(map(int,re.findall(r"\d+",n.get("bounds",""))))
            if len(nums)==4:
                x,y,X,Y=nums
                adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
                return
    raise AssertionError("Botão não encontrado: "+label)

def main():
    global mode
    apk=Path(sys.argv[1])
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==EXPECTED, "APK divergente"
    server=ThreadingHTTPServer(("127.0.0.1",8790),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    checks=[]
    def passed(name):
        checks.append(name);print("PASS:",name,flush=True)
    try:
        adb("install","-r",str(apk)); passed("instalação do APK 0.4 original")
        adb("reverse","tcp:8790","tcp:8790")
        adb("shell","am","start","-W","-n",ACT)
        wait_text("Conectado","ENSAIO ISOLADO");passed("conexão USB simulada e estado de espera")
        tap_text("Salvar e conectar")
        wait_text("Conectado","PRÓXIMA EXTRAÇÃO",absent=("Importar Kiara • espera",))
        passed("salvar e recolher configuração")
        tap_text("Histórico");wait_text("Nenhum resultado confirmado informado.");passed("aba histórico")
        tap_text("Sistema");wait_text("Estúdio Kiara 4.2.1");passed("aba sistema")
        tap_text("Ao vivo");wait_text("ENSAIO ISOLADO")
        adb("shell","am","force-stop",PKG)
        adb("shell","am","start","-W","-n",ACT)
        wait_text("Conectado","ENSAIO ISOLADO",absent=("Salvar e conectar",));passed("persistência após reiniciar")
        mode="offline"
        wait_text("Desconectado","HTTP 503",absent=("ENSAIO ISOLADO",));passed("falha HTTP e ocultação de dados antigos")
        mode="wait"
        wait_text("Conectado","ENSAIO ISOLADO");passed("recuperação automática")
        mode="hold"
        wait_text("Modo de emergência",absent=("ENSAIO ISOLADO",));passed("modo de emergência")
        mode="wait"
        wait_text("Conectado","ENSAIO ISOLADO");passed("retorno ao estado normal")
    finally:
        Path("mobile-test-report.json").write_text(json.dumps({"apk_sha256":EXPECTED,"checks_passed":checks,"total_expected":9,"synthetic":True,"real_media_tested":False,"wifi_tested":False},ensure_ascii=False,indent=2))
        try: adb("reverse","--remove","tcp:8790")
        except Exception: pass
        server.shutdown()

if __name__=="__main__": main()
