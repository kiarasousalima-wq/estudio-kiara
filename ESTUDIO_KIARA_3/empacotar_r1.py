"""Self-contained release, no old launchers or user data."""
import hashlib,json,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TOP="ESTUDIO_KIARA_RECUPERACAO_R1"
runtime=Path(sys.argv[1])
files={}
for name in ("ABRIR_KIARA_R1.bat","SUPERVISOR_KIARA_R1.py","PACOTE_ISOLADO_R1.json","config.json","requirements-capture.txt"):
    files[name]=ROOT/name
for p in (ROOT/"kiara3").rglob("*"):
    if p.is_file() and "__pycache__" not in p.parts and (p.suffix in (".py",".html",".css",".js") or p.parent.name=="media" and p.name in ("bingo.wav","encerramento.mp4","encerramento.webm")):
        files[p.relative_to(ROOT).as_posix()]=p
for p in runtime.rglob("*"):
    if p.is_file() and "__pycache__" not in p.parts:
        files["python_R1/"+p.relative_to(runtime).as_posix()]=p
manifest={}
out=ROOT/"saida_r1";out.mkdir(exist_ok=True)
dest=out/(TOP+".zip")
with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,path in sorted(files.items()):
        raw=path.read_bytes()
        manifest[name]=hashlib.sha256(raw).hexdigest()
        z.writestr(TOP+"/"+name,raw)
    z.writestr(TOP+"/MANIFESTO_R1.json",json.dumps(manifest,indent=2,sort_keys=True))
print("R1 entries:",len(manifest),"zip sha256:",hashlib.sha256(dest.read_bytes()).hexdigest())
