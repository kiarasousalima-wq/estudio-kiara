"""Opt-in, private-LAN operational transport. Separate identity and routes.
No firewall, router, OBS output, or production data migration operations.
"""
import hashlib,hmac,ipaddress,json,os,re,secrets,socket,ssl,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .mobile_control import NativeBackend,NativeControl,PREP,CONF
from .mobile_identity import DPAPI,State,StateLease,sync_dir
from cryptography import x509
from cryptography.x509.oid import NameOID

PORT=18796
PAIR="/operacao/parear"
STATE="/operacao/estado"
OBS="/operacao/obs"
PREP_REAL="/operacao/preparar"
CONF_REAL="/operacao/confirmar"
PRIVATE=tuple(ipaddress.IPv4Network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
def private_host(value):
    addr=ipaddress.IPv4Address(value)
    if not any(addr in net for net in PRIVATE) or int(addr)%256 in (0,255):
        raise ValueError("IPv4 privado obrigatorio")
    return str(addr)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,code,data):
        self.close_connection=True
        raw=json.dumps(data,separators=(",",":")).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        try:self.wfile.write(raw)
        except OSError:pass
    def valid(self):
        return (isinstance(self.connection,ssl.SSLSocket)
            and self.headers.get_all("Host")==[f"{self.server.host}:{PORT}"]
            and not self.headers.get_all("Origin") and not self.headers.get_all("Transfer-Encoding"))
    def token(self):
        h=self.headers.get_all("Authorization") or []
        return h[0][7:] if len(h)==1 and re.fullmatch("Bearer [A-Za-z0-9_-]{43}",h[0]) else None
    def do_GET(self):
        if not self.valid() or self.headers.get_all("Content-Length") not in (None,["0"]):
            return self.reply(403,{"error":"transporte"})
        with self.server.lock:
            token=self.token()
            if not token or not self.server.authorized(token):return self.reply(403,{"error":"acesso"})
            if self.path==STATE:
                return self.reply(200,{"simulation":False,"hold":self.server.backend.hold,
                                       "actions":["ativar_emergencia","obs_automatico","abrir_obs","conectar_obs"]})
            if self.path==OBS:
                return self.reply(200,{"simulation":False,"obs":self.server.backend.obs_mode()})
            return self.reply(404,{"error":"rota"})
    def do_POST(self):
        if not self.valid():return self.reply(403,{"error":"transporte"})
        if self.path not in (PAIR,PREP_REAL,CONF_REAL):return self.reply(404,{"error":"rota"})
        if self.headers.get_all("Content-Type")!=["application/json"]:return self.reply(415,{"error":"json"})
        try:
            size=self.headers.get_all("Content-Length") or []
            if len(size)!=1 or not re.fullmatch("[0-9]{1,4}",size[0]) or not 0<int(size[0])<=1024:raise ValueError()
            raw=self.rfile.read(int(size[0]))
            if len(raw)!=int(size[0]):raise ValueError()
            def unique(pairs):
                o={}
                for k,v in pairs:
                    if k in o:raise ValueError()
                    o[k]=v
                return o
            def bad(_):raise ValueError()
            body=json.loads(raw,object_pairs_hook=unique,parse_constant=bad)
            if type(body) is not dict:raise ValueError()
        except (ValueError,OSError,RecursionError):return self.reply(400,{"error":"json"})
        with self.server.lock:
            if self.path==PAIR:
                code=body.get("pairing")
                if self.headers.get_all("Authorization") or set(body)!={"pairing"} or not isinstance(code,str) or not re.fullmatch("[A-Za-z0-9_-]{43}",code):
                    return self.reply(403,{"error":"pareamento"})
                token=self.server.pair(code)
                return self.reply(200,{"token":token,"simulation":False}) if token else self.reply(403,{"error":"pareamento"})
            token=self.token()
            if not token or not self.server.authorized(token):return self.reply(403,{"error":"acesso"})
            code,result=self.server.control.handle(PREP if self.path==PREP_REAL else CONF,body,token)
            return self.reply(code,result)

class OperationalLan(ThreadingHTTPServer):
    daemon_threads=False
    block_on_close=True
    allow_reuse_address=False
    def __init__(self,server,host,root):
        if os.name!="nt" or server.server_address[0]!="127.0.0.1":raise RuntimeError("Windows local required")
        self.host=private_host(host)
        self.network=ipaddress.IPv4Network(self.host+"/24",strict=False)
        self.lock=threading.RLock()
        self.slots=threading.BoundedSemaphore(8)
        self.backend=NativeBackend(server)
        self.control=NativeControl(self.backend,self.authorized)
        root=Path(root).resolve()
        self.lease=StateLease(root)
        self.marker=root/"revocation.pending"
        self.revocation_fault=False
        self.closing=False
        self.pairing=None;self.pair_deadline=0
        try:
            self.store=State(root,DPAPI())
            cert=x509.load_pem_x509_certificate(self.store.data["cert"].encode("ascii"))
            if cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value!="Kiara operacao local persistente":
                raise RuntimeError("identidade nao operacional")
            if self.marker.exists():
                self.store.digest(None);self.marker.unlink();sync_dir(root)
            self.digest=bytes.fromhex(self.store.data["digest"]) if self.store.data["digest"] else None
            self.context,self.fingerprint=self.store.context()
            super().__init__((self.host,PORT),Handler)
        except BaseException:
            self.lease.close();raise
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
    def verify_request(self,request,addr):
        try:return ipaddress.IPv4Address(private_host(addr[0])) in self.network
        except ValueError:return False
    def get_request(self):
        sock,addr=super().get_request();sock.settimeout(3);return sock,addr
    def process_request(self,request,addr):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request);return
        try:super().process_request(request,addr)
        except BaseException:self.slots.release();raise
    def process_request_thread(self,request,addr):
        try:
            with self.context.wrap_socket(request,server_side=True) as secure:
                super().process_request_thread(secure,addr)
        except (ssl.SSLError,OSError):request.close()
        finally:self.slots.release()
    def handle_error(self,request,client_address):
        # Never expose requests, credentials or stack traces to console.
        pass
    def authorized(self,token):
        with self.lock:
            return not self.closing and not self.revocation_fault and self.digest is not None and isinstance(token,str) and bool(re.fullmatch("[A-Za-z0-9_-]{43}",token)) and hmac.compare_digest(self.digest,hashlib.sha256(token.encode("ascii")).digest())
    def new_payload(self):
        with self.lock:
            if self.closing or self.digest is not None or self.revocation_fault:raise RuntimeError("revogue primeiro")
            self.pairing=secrets.token_urlsafe(32);self.pair_deadline=time.monotonic()+300
            return f"KIARA2|{self.host}|{PORT}|{self.fingerprint}|{self.pairing}"
    def pair(self,code):
        with self.lock:
            if time.monotonic()>=self.pair_deadline:self.pairing=None
            if self.closing or self.revocation_fault or self.digest is not None or self.pairing is None or not hmac.compare_digest(code,self.pairing):return None
            self.pairing=None;token=secrets.token_urlsafe(32);digest=hashlib.sha256(token.encode("ascii")).digest()
            try:self.store.digest(digest)
            except Exception:return None
            self.digest=digest;return token
    def set_control(self,enabled):
        with self.lock:
            if type(enabled) is not bool:raise ValueError("boolean required")
            if enabled and (self.closing or self.digest is None or self.revocation_fault):raise RuntimeError("pareamento obrigatorio")
            self.control.set_control(enabled)
    def revoke(self):
        with self.lock:
            if self.closing:raise RuntimeError('servico encerrando')
            self.revocation_fault=True;self.digest=None;self.pairing=None
            self.control.set_control(False)
            try:
                with self.marker.open("xb") as f:
                    f.write(b"pending\n");f.flush();os.fsync(f.fileno())
                sync_dir(self.marker.parent)
            except FileExistsError:pass
            self.store.digest(None)
            self.marker.unlink();sync_dir(self.marker.parent)
            self.revocation_fault=False
    def server_close(self):
        try:super().server_close()
        finally:self.lease.close()

class MobileService:
    """Lifetime owned by the existing desktop process. Never auto-enables."""
    def __init__(self,server,host,root):
        self.lan=OperationalLan(server,host,root)
        self.thread=threading.Thread(target=self.lan.serve_forever,kwargs={"poll_interval":.1},daemon=True)
        self.closed=False
        try:self.thread.start()
        except BaseException:self.lan.server_close();raise
    def close(self):
        if self.closed:return
        self.closed=True
        with self.lan.lock:
            self.lan.closing=True
            self.lan.set_control(False)
            self.lan.pairing=None
        self.lan.shutdown()
        self.lan.server_close()
        self.thread.join(8)
        if self.thread.is_alive():raise RuntimeError("mobile service did not close")
    def console(self):
        print("KIARA MOBILE OPERACIONAL: comandos alteram o sistema real. Controle inicialmente bloqueado.",flush=True)
        print("P parear | H habilitar | D bloquear | R revogar",flush=True)
        while not self.closed:
            try:
                cmd=input("Mobile> ").strip().upper()
                if self.closed:break
                if cmd=="P":print("Codigo privado de 5 minutos:",self.lan.new_payload(),flush=True)
                elif cmd=="H" and input("Digite OPERACAO REAL: ").strip()=="OPERACAO REAL":
                    if self.closed:break
                    self.lan.set_control(True);print("Controle real habilitado.",flush=True)
                elif cmd=="D":self.lan.set_control(False);print("Controle bloqueado.",flush=True)
                elif cmd=="R" and input("Digite REVOGAR: ").strip()=="REVOGAR":
                    if self.closed:break
                    self.lan.revoke();print("Autorizacao revogada.",flush=True)
            except (EOFError,KeyboardInterrupt):
                self.lan.set_control(False);break
            except Exception:
                print("Operacao local recusada. Se revogacao falhou, mantenha bloqueado e tente novamente.",flush=True)
