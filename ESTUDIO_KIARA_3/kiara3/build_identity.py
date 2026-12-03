"""Release RECUPERACAO-R2 identity. Mobile protocol version remains unchanged."""
import hashlib
import json
import os
import re
import socket
from contextlib import contextmanager
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

RELEASE="KIARA-PC-RECUPERACAO-R2"
BUILD="recuperacao-r2"
PORT=8815
LEGACY_PORTS=(8814,8813,8790,8773,8774,18790,18900)
MOBILE_PORT=18796

def installation_id(root):
    return hashlib.sha256(os.path.normcase(str(Path(root).resolve())).encode("utf-8")).hexdigest()

def expected(root, run_id):
    if not isinstance(run_id,str) or not re.fullmatch(r"[a-f0-9]{32}",run_id):
        raise ValueError("Identificador de execução inválido.")
    return {"release":RELEASE,"build":BUILD,"installation_id":installation_id(root),"run_id":run_id}

def exact_health(data, identity):
    return isinstance(data,dict) and data.get("ok") is True and all(data.get(k)==v for k,v in identity.items())

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def probe(port,identity):
    try:
        opener=build_opener(ProxyHandler({}),NoRedirect())
        with opener.open(f"http://127.0.0.1:{port}/healthz",timeout=2) as response:
            body=response.read(8193)
        return len(body)<=8192 and exact_health(json.loads(body),identity)
    except (OSError,ValueError,TypeError):
        return False

def bind_guard(port,host="127.0.0.1", *, recovery=False):
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        elif recovery:
            # Match the HTTP server on POSIX so TIME_WAIT does not block
            # a new instance after our own child exits. Never use SO_REUSEPORT.
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind((host,port))
        if recovery:
            sock.listen(1)  # A live listener must still cause failure.
        return sock
    except OSError:
        sock.close()
        raise RuntimeError(f"Porta {port} indisponível. Feche outra instância manualmente; nenhum processo foi encerrado.") from None

@contextmanager
def legacy_guards(ports=LEGACY_PORTS,mobile_port=MOBILE_PORT):
    """Reserve known legacy loopback ports; no old content served.
    Custom ports are not covered. Mobile retains 18796 for APK compatibility.
    """
    held=[]
    try:
        for port in ports:
            held.append(bind_guard(port))
        if mobile_port is not None:
            check=bind_guard(mobile_port,"0.0.0.0")
            check.close()
        yield
    finally:
        for sock in reversed(held):
            sock.close()

def verify_package(root):
    """Immutable release files only; migrated config is intentionally mutable."""
    root=Path(root).resolve()
    manifest=json.loads((root/"MANIFESTO_R2.json").read_text(encoding="utf-8"))
    if not isinstance(manifest,dict) or len(manifest)<40 or "kiara3/server.py" not in manifest:
        raise ValueError("Manifesto RECUPERACAO-R2 incompleto.")
    for name,digest in manifest.items():
        path=root/name
        if not isinstance(name,str) or not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError("Arquivo RECUPERACAO-R2 ausente ou fora da instalação.")
        if name=="config.json":
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError("Arquivo RECUPERACAO-R2 alterado: "+name)
