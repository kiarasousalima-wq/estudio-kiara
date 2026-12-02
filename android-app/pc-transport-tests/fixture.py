"""Only an isolated Linux test fixture. Exact original Handler and NativeControl.
No Windows DPAPI, OBS socket, production account, listener outside loopback or real command.
The emulator's 10.0.2.2 is the host loopback alias.
"""
import hashlib, hmac, json, re, secrets, ssl, sys, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from kiara3.mobile_lan import Handler, PORT
from kiara3.mobile_control import NativeControl

root=Path(sys.argv[1])
pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert((root/"cert.pem").read_text())).hexdigest()
class Backend:
    def __init__(self):
        self.hold=False
        self.mode="manual"
        self.rev=0
        self.calls=[]
    def revision(self):return self.rev
    def obs_mode(self):return self.mode
    def apply(self,action,expected):
        if self.rev!=expected:return "stale"
        if action=="obs_automatico":self.mode="automatico"
        elif action=="ativar_emergencia":self.hold=True
        else:return "rejected"
        self.rev+=1
        self.calls.append(action)
        (root/"observed.json").write_text(json.dumps({"actions":self.calls,"hold":self.hold,"obs":self.mode}))
        return "verificado"
class Fixture(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self):
        self.host="10.0.2.2"
        self.lock=threading.RLock()
        self.backend=Backend()
        self.digest=None
        self.pairing=secrets.token_urlsafe(32)
        self.control=NativeControl(self.backend,self.authorized)
        super().__init__(("127.0.0.1",PORT),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(root/"cert.pem",root/"key.pem")
        self.socket=ctx.wrap_socket(self.socket,server_side=True)
    def authorized(self,token):
        return bool(self.digest and isinstance(token,str) and re.fullmatch("[A-Za-z0-9_-]{43}",token) and hmac.compare_digest(self.digest,hashlib.sha256(token.encode("ascii")).digest()))
    def pair(self,code):
        if self.digest is not None or not hmac.compare_digest(self.pairing,code):return None
        token=secrets.token_urlsafe(32)
        self.digest=hashlib.sha256(token.encode("ascii")).digest()
        # Simulates the operator enabling the test gate locally; no actual OBS backend.
        self.control.set_control(True)
        return token
with Fixture() as server:
    (root/"ready.json").write_text(json.dumps({"pin":pin,"pairing":server.pairing}))
    server.serve_forever(poll_interval=.1)
