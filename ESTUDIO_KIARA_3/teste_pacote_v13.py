"""Exercise the actual distributable on Windows. No external source polling or OBS commands."""
import os,sys,json,hashlib,subprocess,tempfile,zipfile,time,socket
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError

ROOT=Path(__file__).resolve().parent
archive=ROOT/"saida_v13/ESTUDIO_KIARA_PC_V13.zip"
with tempfile.TemporaryDirectory(prefix="kiara v13 test ") as d:
    d=Path(d)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(d)
    new=d/"ESTUDIO_KIARA_V13"
    manifest=json.loads((new/"MANIFESTO_V13.json").read_text())
    assert set(manifest)=={p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file() and p.name!="MANIFESTO_V13.json"}
    for p,h in manifest.items():assert hashlib.sha256((new/p).read_bytes()).hexdigest()==h,p
    for p in ("INICIAR_KIARA_3.bat","ATUALIZAR_KIARA_3.bat","PREPARAR_AMBIENTE.py","SUPERVISOR_KIARA_3.py","instalar_kiara.py","VERSAO3.json"):
        assert not (new/p).exists(),p
    def run(script,*args):
        return subprocess.run([sys.executable,"-E","-s",script,*map(str,args)],cwd=new,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=20)
    missing=run("SUPERVISOR_KIARA_V13.py")
    assert missing.returncode==1,missing.stdout+missing.stderr
    assert not (new/"dados").exists()
    old=d/"old v12";old.mkdir()
    (old/"VERSAO3.json").write_text('{"product":"estudio-kiara-3","sequence":12}')
    (old/"config.json").write_text('{"agenda":{"weekly":[]}}')
    setup="""from pathlib import Path
import sys
from kiara3.storage import Store
from kiara3.core import ANIMAL_IMAGES
p=Path(sys.argv[1]);s=Store(p/'dados/kiara.sqlite3')
s.set_setting('hold',False);s.close()
art=p/'kiara3/static/assets';art.mkdir(parents=True)
for name in (*ANIMAL_IMAGES,'kiara_espera'):(art/(name+'.png')).write_bytes(b'synthetic-art')
(p/'dados/obs_password.dpapi').write_bytes(b'synthetic-secret')
(p/'old.bat').write_bytes(b'legacy')
"""
    a=run("-c",setup,old);assert a.returncode==0,a.stderr
    before={p.relative_to(old).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in old.rglob("*") if p.is_file()}
    m=run("MIGRAR_DADOS_V13.py",old)
    assert m.returncode==0,m.stdout+m.stderr
    assert not (new/"dados/obs_password.dpapi").exists() and not (new/"old.bat").exists()
    assert before=={p.relative_to(old).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in old.rglob("*") if p.is_file()}
    direct=run("-m","kiara3.server")
    assert direct.returncode!=0,"legacy launch was allowed"
    env={**os.environ,"KIARA_V13_RUN_ID":"f"*32}
    start="from kiara3.server import KiaraServer,main;KiaraServer.start_poller=lambda self:None;main(['--isolated-v13','--port','8813'])"
    p=subprocess.Popen([sys.executable,"-E","-s","-c",start],cwd=new,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    try:
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            if p.poll() is not None:raise RuntimeError(p.communicate()[0].decode(errors="replace"))
            try:
                with urlopen("http://127.0.0.1:8813/healthz",timeout=1) as r:health=json.load(r)
                break
            except OSError:time.sleep(.25)
        else:raise AssertionError("new server did not respond")
        assert health["release"]=="KIARA-PC-V13" and health["run_id"]=="f"*32,health
        assert len(health["installation_id"])==64
        with urlopen("http://127.0.0.1:8813/painel",timeout=2) as r:html=r.read().decode()
        assert "Palpites Hoje da Kiara V13" in html and "127.0.0.1:8813/live" in html
        guard=socket.socket()
        try:
            if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):guard.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            try:guard.bind(("127.0.0.1",8790))
            except OSError:pass
            else:raise AssertionError("legacy port not reserved")
        finally:guard.close()
        print("PASS: package manifest, migration source unchanged, launch gate, actual HTTP identity and legacy port guard.")
    finally:
        p.terminate()
        p.communicate(timeout=10)
