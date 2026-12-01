"""Apply the exclusive Windows bind fix to the exact tested source."""
import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1])/'pairing_lan.py'
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='f86bb608808d295494a94b59cab05f64eb9aa688b75ebce865fe89b46f1e3bd6'
s=raw.decode('utf-8')
assert s.count('import ipaddress\n')==1 and s.count('class LanLab(PersistentLab):\n')==1
s=s.replace('import ipaddress\n','import ipaddress\nimport os\nimport socket\n',1)
s=s.replace('class LanLab(PersistentLab):\n',"""class LanLab(PersistentLab):
    # Windows SO_REUSEADDR allows a second listener on an active address.
    allow_reuse_address=os.name!='nt'
    def server_bind(self):
        if os.name=='nt':
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
""",1)
raw=s.encode('utf-8')
assert hashlib.sha256(raw).hexdigest()=='ec7f0824cb63067061768ba383a19e00f0f0c8f177ecc7763d50ab55a13fc4c4'
p.write_bytes(raw)
print('PASS: exclusive Windows bind patch matches tested candidate')
