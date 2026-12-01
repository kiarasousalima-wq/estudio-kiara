"""Exact compiled 0.10 APK, synthetic HTTPS peer on emulator host alias.
Exercises actual Android Wi-Fi network binding, UI, TLS pin and local Keystore.
Not physical Wi-Fi, Windows or the original persistent server.
"""
import hashlib,hmac,http.server,json,secrets,ssl,subprocess,tempfile,threading,shlex,sys,time
from pathlib import Path
from test04_emulator import adb,wait_text,tap_text,snapshot

PKG="br.com.kiara.mobile.lanpairing"
ACT=PKG+"/br.com.kiara.mobile.MainActivity"
EXPECTED="20d4fd0c56456917a02a280d272a6b0fc64ba6c2ff5188ff14dbf6ba95d2785a"
HOST="10.0.2.2";PORT=18795

def lab():
    adb("shell","am","start","-W","-n",ACT)
    tap_text("Configurar conexão")
    tap_text("Pareamento seguro • ensaio")
    wait_text("PAREAMENTO SEGURO • ENSAIO")

def enter(payload):
    # The synthetic code is long; input in bounded chunks so the emulator's
    # keyboard queue cannot drop a large batch. Do not print any secret.
    tree=wait_text("PAREAMENTO SEGURO • ENSAIO")
    import re
    for n in tree.iter("node"):
        if n.get("class")=="android.widget.EditText":
            x,y,X,Y=map(int,re.findall(r"\d+",n.get("bounds","")))
            adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
            adb("shell","input","keycombination","KEYCODE_CTRL_LEFT","KEYCODE_A")
            adb("shell","input","keyevent","KEYCODE_DEL")
            for part in re.findall(r"[^|]{1,12}|\|",payload):
                if part=="|":
                    adb("shell","input","keycombination","KEYCODE_SHIFT_LEFT","KEYCODE_BACKSLASH")
                else:
                    adb("shell","input text "+shlex.quote(part))
                time.sleep(.12)
            # Inspect only length of the password mask, never its contents.
            nodes=[n for n in snapshot().iter("node") if n.get("class")=="android.widget.EditText"]
            assert len(nodes)==1,"pair field count"
            length=len(nodes[0].get("text",""))
            assert length==len(payload),f"synthetic input length {length}, expected {len(payload)}"
            adb("shell","input","keyevent","KEYCODE_BACK")
            tap_text("Parear uma vez");return
    raise AssertionError("pair field not found")

def main():
    apk=Path(sys.argv[1])
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==EXPECTED,"APK mismatch"
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);cert=root/"cert.pem";key=root/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1","-nodes","-days","1","-subj","/CN=Kiara synthetic Android LAN","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
        pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
        pairing=secrets.token_urlsafe(32);token=secrets.token_urlsafe(32)
        state={"paired":False,"revoked":False,"pairs":0,"reads":0}
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,code,data):
                raw=json.dumps(data).encode();self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
            def valid(self):return self.headers.get_all("Host")==[f"{HOST}:{PORT}"]
            def do_POST(self):
                if self.path!="/ensaio/parear" or not self.valid():return self.reply(404,{"error":"route"})
                state["pairs"]+=1
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=1024:return self.reply(400,{"error":"body"})
                body=json.loads(self.rfile.read(n))
                if state["paired"] or not hmac.compare_digest(body.get("pairing",""),pairing):return self.reply(403,{"error":"pair"})
                state["paired"]=True;self.reply(200,{"token":token,"simulation":True})
            def do_GET(self):
                if self.path!="/ensaio/estado" or not self.valid():return self.reply(404,{"error":"route"})
                if state["revoked"] or not state["paired"] or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+token):return self.reply(403,{"error":"access"})
                state["reads"]+=1;self.reply(200,{"simulation":True,"hold":False})
        class Server(http.server.ThreadingHTTPServer):
            allow_reuse_address=True
            def get_request(self):
                s,a=super().get_request();s.settimeout(5)
                try:return ctx.wrap_socket(s,server_side=True),a
                except (OSError,ssl.SSLError):s.close();raise
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key)
        server=Server(("127.0.0.1",PORT),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            adb("install","-r",str(apk));adb("shell","svc","wifi","enable")
            lab();passed("native pairing screen")
            wrong=("1" if pin.startswith("0") else "0")+pin[1:]
            enter(f"KIARA1|{HOST}|{PORT}|{wrong}|{pairing}")
            wait_text("Identidade TLS recusada.");assert state["pairs"]==0;passed("incorrect pin blocks credential transmission")
            enter(f"KIARA1|{HOST}|{PORT}|{pin}|{pairing}")
            wait_text("Pareamento salvo.");assert state["pairs"]==1;passed("one pairing via Wi-Fi alias")
            tap_text("Consultar ensaio");wait_text("Ensaio conectado");assert state["reads"]==1;passed("authenticated read")
            adb("shell","am","force-stop",PKG);lab()
            wait_text("Autorização local salva.");tap_text("Consultar ensaio");wait_text("Ensaio conectado")
            assert state["pairs"]==1 and state["reads"]==2;passed("stored authorization survives app restart")
            state["revoked"]=True;tap_text("Consultar ensaio");wait_text("Ensaio não confirmado");passed("revoked authorization refused")
            tap_text("Remover autorização local")
            # Android alert buttons can be capitalized by the platform.
            dialog=wait_text("Revogue também no computador")
            import re
            buttons=[n for n in dialog.iter("node") if n.get("resource-id")=="android:id/button1" and n.get("text","").casefold()=="remover"]
            assert len(buttons)==1,"positive removal confirmation not identified"
            x,y,X,Y=map(int,re.findall(r"\d+",buttons[0].get("bounds","")))
            adb("shell","input","tap",str((x+X)//2),str((y+Y)//2))
            wait_text("Credencial local removida.")
            adb("shell","am","force-stop",PKG);lab()
            wait_text("Aguardando pareamento.")
            assert state["pairs"]==1 and state["reads"]==2
            passed("local credential removal survives app restart")
        finally:
            Path("mobile10-test-report.json").write_text(json.dumps({"apk_sha256":EXPECTED,"checks_passed":checks,"total_expected":7,"synthetic":True,"physical_wifi":False,"windows_server":False},indent=2))
            adb("shell","am","force-stop",PKG);server.shutdown();server.server_close();thread.join(3)

if __name__=="__main__":main()
