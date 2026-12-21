"""Test the exact official V8 updater against the exact candidate archive, offline."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OLD_SHAS = {8: "5a7059c84ae0fe5a1b985ba708845f3fe99939cad75f3986e943d5f86f0649c4",
            9: "764308aefad6792e7abcf628c1ae7da36ef2fb9330ab3eb70e523358f08c21c7"}
TOP = "ESTUDIO_KIARA_3/"
EXPECTED = {"VERSAO3.json", "DIAGNOSTICO_KIARA_3.py", "kiara3/sources.py",
            "kiara3/stats.py", "kiara3/storage.py", "kiara3/server.py",
            "kiara3/static/painel.js"}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def manifest(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        m = json.loads(z.read(TOP + "MANIFESTO3.json"))
        assert set(m) | {"MANIFESTO3.json"} == {n[len(TOP):] for n in z.namelist() if not n.endswith("/")}
        for name,digest in m.items():
            assert sha(z.read(TOP+name)) == digest
        return m

def main():
    archive = Path(sys.argv[1]).resolve()
    metadata = Path(sys.argv[2]).resolve()
    start = int(sys.argv[3])
    old_archive = ROOT / f"publicacao3/ESTUDIO_KIARA_3_V{start}.zip"
    assert sha(old_archive.read_bytes()) == OLD_SHAS[start]
    meta = json.loads(metadata.read_text(encoding="utf-8"))
    assert meta == {"product":"estudio-kiara-3","sequence":10,"version":"4.2.1","sha256":sha(archive.read_bytes())}
    old, new = manifest(old_archive), manifest(archive)
    assert set(old) == set(new), (set(old)-set(new), set(new)-set(old))
    assert {k for k in old if old[k] != new[k]} == (EXPECTED if start == 8 else {"VERSAO3.json", "kiara3/storage.py"})
    with tempfile.TemporaryDirectory(prefix="kiara ensaio ") as folder:
        base = Path(folder) / "Instalacao acentuada ç"
        base.mkdir()
        with zipfile.ZipFile(old_archive) as z:
            z.extractall(base)
        origin = base / TOP.rstrip("/")
        code = r'''
import hashlib,json,sqlite3,sys
from pathlib import Path
from kiara3 import updater
from kiara3.storage import Store
from instalar_kiara import promote_install
origin=Path.cwd()
archive=Path(sys.argv[1]).read_bytes()
meta=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
assert updater.local_sequence(origin)==int(sys.argv[3])
class Response:
    def __init__(self,data,url):self.data,self.url=data,url
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def geturl(self):return self.url
    def read(self,n=-1):return self.data if n<0 else self.data[:n]
def opener(req,timeout=0):
    url=req.full_url
    return Response(json.dumps(meta).encode() if url.endswith("LATEST3.json") else archive,url)
custom={"assets/arte.png":b"arte privada de teste",
        "kiara3/static/assets/kiara.png":b"imagem particular de teste",
        "kiara3/static/media/encerramento.webm":b"video particular de teste",
        "dados/musica.wav":b"audio de teste",
        "modelos/modelo.bin":b"modelo de teste"}
for relative, data in custom.items():
    f=origin/relative;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
config=json.loads((origin/"config.json").read_text(encoding="utf-8"))
config["maintenance_fixture"]="preservar"
(origin/"config.json").write_text(json.dumps(config,ensure_ascii=False),encoding="utf-8")
db=origin/"dados/kiara.sqlite3"
store=Store(db)
store.set_setting("hold",True)
store.set_setting("publishing",False)
store.add_event("rio","2026-11-28T14:20:00-03:00","Fixture isolada")
store.close()
promote_install(origin)
def snapshot(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
before=snapshot(origin)
assert updater.check(origin,opener=opener)["available"]
try:
    updater.install(origin,opener=opener,running=lambda:True)
except updater.UpdateError:pass
else:raise AssertionError("instalacao aberta aceita")
target=updater.install(origin,opener=opener,running=lambda:False)
assert updater.local_sequence(target)==10
assert snapshot(origin)==before
for relative,data in custom.items():assert (target/relative).read_bytes()==data
assert (target/"config.json").read_bytes()==(origin/"config.json").read_bytes()
assert (target/"dados/kiara.sqlite3").read_bytes()==db.read_bytes()
con=sqlite3.connect(target/"dados/kiara.sqlite3")
try:
    assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert con.execute("select count(*) from events").fetchone()[0]==1
    assert con.execute("select value from settings where key='hold'").fetchone()[0]=="true"
    assert con.execute("select value from settings where key='publishing'").fetchone()[0]=="false"
finally:con.close()
assert (origin.parent/"current_program.txt").read_text("utf-8").strip()==str(target)
assert not list(origin.parent.glob(".kiara-update-*"))
try:
    updater.install(origin,opener=opener,running=lambda:False)
except updater.UpdateError:pass
else:raise AssertionError("destino existente aceito")
assert snapshot(origin)==before
print("PASS: atualizador original exato, ponteiro, origem intacta, SQLite e midias particulares preservados; instalacao aberta e destino existente recusados")
'''
        subprocess.run([sys.executable,"-c",code,str(archive),str(metadata),str(start)],cwd=origin,
                       env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PYTHONUTF8":"1"},check=True)
    print("PASS: mesmos arquivos de programa; alteracoes limitadas aos caminhos autorizados")
if __name__=="__main__":
    main()
