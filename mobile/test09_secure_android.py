"""Only for Android emulator. Synthetic TLS peer, no production Kiara."""
import hashlib,hmac,http.server,json,re,secrets,ssl,subprocess,tempfile,threading
from pathlib import Path

PKG="br.com.kiara.mobile.pairinglab"
TEST=PKG+".test/br.com.kiara.mobile.SecurePairingInstrument"
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True,stderr=subprocess.STDOUT,timeout=70)
def phase(name,count,**args):
    adb("shell","am","force-stop",PKG)
    command=["shell","am","instrument","-w","-e","phase",name]
    for k,v in args.items():command.extend(["-e",k,str(v)])
    # All parameters are disposable simulation values, not production secrets.
    out=adb(*command,TEST)
    if f"PASS_SECURE_STORE {name} {count}" not in out or "FAIL_SECURE_STORE" in out:
        raise AssertionError(f"Android phase {name} failed: {out[-2000:]}")
    print(f"PASS: {name} ({count} assertions)",flush=True)

def main():
    phase("save",11);phase("restore",13);phase("forgotten",3)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        cert=root/"cert.pem";key=root/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1","-nodes","-days","1","-subj","/CN=Kiara synthetic Android lab","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
        pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
        pairing=secrets.token_urlsafe(32);token=secrets.token_urlsafe(32)
        state={"paired":False,"revoked":False,"pair_calls":0,"reads":0}
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,code,value):
                raw=json.dumps(value).encode();self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
            def do_POST(self):
                if self.path!="/ensaio/parear":return self.reply(404,{"error":"route"})
                state["pair_calls"]+=1
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=1024:return self.reply(400,{"error":"body"})
                body=json.loads(self.rfile.read(n))
                if state["paired"] or not hmac.compare_digest(body.get("pairing",""),pairing):return self.reply(403,{"error":"pair"})
                state["paired"]=True;self.reply(200,{"token":token,"simulation":True})
            def do_GET(self):
                if self.path!="/ensaio/estado":return self.reply(404,{"error":"route"})
                if state["revoked"] or not state["paired"] or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+token):return self.reply(403,{"error":"access"})
                state["reads"]+=1;self.reply(200,{"simulation":True,"hold":False})
        class Server(http.server.ThreadingHTTPServer):
            def get_request(self):
                s,a=super().get_request();s.settimeout(5)
                try:return ctx.wrap_socket(s,server_side=True),a
                except (OSError,ssl.SSLError):s.close();raise
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key)
        server=Server(("127.0.0.1",0),Handler);port=server.server_port
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            adb("reverse",f"tcp:{port}",f"tcp:{port}")
            phase("pair",6,port=port,pin=pin,paircode=pairing)
            assert state["pair_calls"]==1,"wrong certificate or duplicate sent request"
            phase("reconnect",2);assert state["reads"]==2
            state["revoked"]=True;phase("revoked",3)
            phase("forgotten",3)
            print("PASS: exactly one pairing request, two authenticated reads, revocation and cleanup",flush=True)
        finally:
            try:adb("reverse","--remove",f"tcp:{port}")
            finally:server.shutdown();server.server_close();thread.join(3)
    print("PASS: AndroidKeyStore + native TLS synthetic integration",flush=True)
if __name__=="__main__":main()
