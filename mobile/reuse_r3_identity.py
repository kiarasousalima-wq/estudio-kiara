"""Extract only reusable production-neutral primitives from the exact R3 kit.
No lab server or simulation imported into the application.
Run during build, not on the operator's machine.
"""
import ast,hashlib,sys,zipfile
from pathlib import Path
R3="9acdac6eface1f9c311f6b220466b483deb25d4f7a4a29f24ef66808860f67c2"
def main():
    source=Path(sys.argv[1]);dest=Path(sys.argv[2])
    assert hashlib.sha256(source.read_bytes()).hexdigest()==R3
    with zipfile.ZipFile(source) as z:
        assert z.testzip() is None
        manifest=z.read("SHA256SUMS.txt").decode().splitlines()
        assert len(manifest)==356
        for row in manifest:
            h,n=row.split("  ",1)
            assert hashlib.sha256(z.read(n)).hexdigest()==h
        def take(file,names):
            s=z.read("tls/"+file).decode()
            tree=ast.parse(s)
            found={n.name:ast.get_source_segment(s,n) for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef))}
            return "\n\n".join(found[name] for name in names)
        out="""# Reused, exact R3 primitives; generated from verified archive.
import ctypes
import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import ssl
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
"""
        out+="\n\n"+take("persistent_tls.py",["DPAPI","State"])
        out=out.replace("Kiara local ensaio persistente","Kiara operacao local persistente")
        out+="\n\n"+take("guarded_lan.py",["StateLease","sync_dir"])+"\n"
        compile(out,str(dest),"exec")
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(out,encoding="utf-8")
    print("PASS: R3 356 hashes; DPAPI, identity, lease and journal primitives reused")
if __name__=="__main__":main()
