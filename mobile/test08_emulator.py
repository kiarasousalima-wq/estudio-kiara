"""Exercise exact compiled APK 0.8 in Android emulator, with synthetic HTTP data.
No real Kiara, no live broadcast, no administrative commands.
"""
import datetime as dt
import hashlib
import json
import shlex
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from test04_emulator import adb, wait_text, tap_text

PKG="br.com.kiara.mobile.fullquery"
ACT=PKG+"/br.com.kiara.mobile.MainActivity"
EXPECTED="873191ef148b7765ccf19bf526c7c6763ec05362458237bdeafef19a90df7c8b"
mode="wait"
paths=[]
def state():
    tz=dt.timezone(dt.timedelta(hours=-3))
    now=dt.datetime.now(tz).replace(microsecond=0)
    result={"game":"rio","label":"HISTORICO ENSAIO","draw_at":now.isoformat(),
            "display":"resultado","verification":{"prizes":["0123","0002","0003","0004","0005","0006","123"]}}
    next_event={"game":"look","label":"AGENDA ENSAIO","draw_at":(now+dt.timedelta(minutes=25)).isoformat(),"display":"aguardando"}
    phase="emergencia" if mode=="hold" else "espera"
    return {"connected":True,"version":"4.2.1","hold":mode=="hold",
            "publishing":mode!="hidden","phase":phase,"schema":1,"now":now.isoformat(),
            "presentation":{"phase":phase,"events":[],"next":next_event},
            "historical_results":[result],"coordinator":"ok","backup":"ok","obs_sync":"desativado"}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        paths.append(self.path)
        if self.path not in ("/api/mobile/state","/api/resumo"):return self.send_error(404)
        if mode=="offline":return self.reply(503,{"connected":False})
        if mode=="summary" and self.path=="/api/mobile/state":return self.reply(404,{"error":"rota não autorizada"})
        data=state()
        if self.path=="/api/resumo":
            data={k:v for k,v in data.items() if k not in ("schema","now","presentation","historical_results")}
        if mode=="invalid":data["schema"]=99
        self.reply(200,data)
    def reply(self,code,data):
        raw=json.dumps(data).encode()
        self.send_response(code);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)));self.end_headers()
        try:self.wfile.write(raw)
        except OSError:pass
    def do_POST(self):
        paths.append("POST "+self.path);self.send_error(405)
    def log_message(self,*args):pass

def main():
    global mode
    apk=Path(sys.argv[1])
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==EXPECTED,"APK divergente"
    server=ThreadingHTTPServer(("127.0.0.1",8788),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    try:
        adb("install","-r",str(apk));passed("instalação do APK 0.8 original")
        # Emulator's host-loopback alias; no code changes to APK.
        # Android names activity preferences by local class name.
        adb("shell","svc","wifi","enable")
        xml='<?xml version="1.0" encoding="utf-8" standalone="yes" ?><map><string name="lan07-endpoint">http://10.0.2.2:8788</string></map>'
        script="mkdir -p shared_prefs; printf %s "+shlex.quote(xml)+" > shared_prefs/br.com.kiara.mobile.MainActivity.xml; cp shared_prefs/br.com.kiara.mobile.MainActivity.xml shared_prefs/MainActivity.xml"
        adb("shell","run-as "+PKG+" sh -c "+shlex.quote(script))
        adb("shell","am","start","-W","-n",ACT)
        wait_text("Conectado","PRÓXIMA EXTRAÇÃO","AGENDA ENSAIO",seconds=90);passed("consulta detalhada e próxima extração")
        tap_text("Histórico");wait_text("HISTORICO ENSAIO","0123");passed("histórico e valor preservado com zero inicial")
        mode="hidden"
        wait_text("Histórico indisponível",absent=("0123","HISTORICO ENSAIO"));passed("publicação desativada oculta histórico")
        mode="hold"
        tap_text("Ao vivo");wait_text("Modo de emergência",absent=("AGENDA ENSAIO","0123"));passed("emergência bloqueia apresentação")
        mode="offline"
        wait_text("Desconectado","HTTP 503",absent=("AGENDA ENSAIO","0123"));passed("falha HTTP não mostra dados antigos")
        mode="wait"
        wait_text("Conectado","AGENDA ENSAIO");passed("recuperação automática")
        mode="summary"
        wait_text("Conectado","Consulta local",absent=("AGENDA ENSAIO",));passed("compatibilidade com gateway 0.6")
        mode="invalid"
        wait_text("Desconectado",absent=("AGENDA ENSAIO","0123"));passed("esquema desconhecido bloqueado")
        mode="wait"
        tap_text("Sistema");wait_text("Estúdio Kiara 4.2.1");passed("aba sistema")
        assert paths and set(paths)=={"/api/mobile/state","/api/resumo"},paths
        passed("somente rotas de leitura autorizadas")
    finally:
        Path("mobile08-test-report.json").write_text(json.dumps({"apk_sha256":EXPECTED,"checks_passed":checks,"total_expected":11,"synthetic":True,"real_media_tested":False,"physical_wifi_tested":False,"udp_discovery_tested":False,"requests":paths},ensure_ascii=False,indent=2))
        try:adb("shell","am","force-stop",PKG)
        except Exception:pass
        server.shutdown()
        server.server_close()

if __name__=="__main__":main()
