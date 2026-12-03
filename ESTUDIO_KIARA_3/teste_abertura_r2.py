"""Launch the distributed BAT, not a test substitute for the server."""
import os,sys,tempfile,zipfile,subprocess,time,json,hashlib
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError
ROOT=Path(__file__).resolve().parent
archive=ROOT/"saida_r2/ESTUDIO_KIARA_RECUPERACAO_R2.zip"
with tempfile.TemporaryDirectory(prefix="Kiara clean test ") as d:
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(d)
    root=Path(d)/"ESTUDIO_KIARA_RECUPERACAO_R2"
    assert not (root/"dados").exists()
    assert not (root/"MIGRACAO_R2.json").exists()
    manifest=json.loads((root/"MANIFESTO_R2.json").read_text())
    for name,sha in manifest.items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==sha
    env={**os.environ,"PATH":str(Path(os.environ["SystemRoot"])/"System32"),"PYTHONPATH":"invalid-old-python","PYTHONHOME":"invalid-old-python"}
    cmd=str(Path(os.environ["SystemRoot"])/"System32/cmd.exe")
    log=Path(d)/"run.log"
    with log.open("wb") as stream:
        p=subprocess.Popen([cmd,"/d","/c","ABRIR_KIARA_R2.bat","--offline","--no-browser"],cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+55
            while time.monotonic()<deadline:
                if p.poll() is not None:
                    raise RuntimeError(log.read_text(encoding="utf-8",errors="replace"))
                try:
                    with urlopen("http://127.0.0.1:8815/healthz",timeout=1) as r:health=json.load(r)
                    break
                except OSError:time.sleep(.4)
            else:raise RuntimeError(log.read_text(encoding="utf-8",errors="replace"))
            assert health["release"]=="KIARA-PC-RECUPERACAO-R2",health
            for path in ("/painel","/live"):
                with urlopen("http://127.0.0.1:8815"+path,timeout=3) as r:
                    assert r.status==200 and len(r.read())>1000
            with urlopen("http://127.0.0.1:8815/api/state",timeout=3) as r:state=json.load(r)
            assert state["hold"] is True and state["publishing"] is False
            assert (root/"dados/kiara.sqlite3").exists()
            assert not (root/"MIGRACAO_R2.json").exists()
            print("PASS: actual BAT + embedded runtime + fresh database + all 3 URLs + safety pause; no migration, old data or system Python",flush=True)
        finally:
            subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait(timeout=15)
