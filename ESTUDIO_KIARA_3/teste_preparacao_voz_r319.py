"""Windows embedded-runtime preparation; synthetic placeholder model only."""
import hashlib,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
archive,stage=map(Path,sys.argv[1:3])
archive=archive.resolve();stage=stage.resolve()
def run(root,*args,success=True):
    cmd=[str(root/"python_R2/python.exe"),"-E","-s","-X","utf8",*map(str,args)]
    p=subprocess.run(cmd,cwd=root,capture_output=True,text=True,encoding="utf-8",timeout=180)
    assert (p.returncode==0)==success,(p.returncode,p.stdout[-1000:],p.stderr[-1000:])
    return p.stdout
def hashes(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix!=".pyc"}
with tempfile.TemporaryDirectory(prefix="Kiara voz R319 ") as d:
    d=Path(d)
    model=d/"existing model";model.mkdir()
    for name,value in {"model.bin":b"synthetic placeholder not a real model","config.json":b"{}","tokenizer.json":b"{}","vocabulary.txt":b"sample"}.items():
        (model/name).write_bytes(value)
    original_model=hashes(model)
    bad=d/"bad";bad.mkdir();(bad/"invalid.txt").write_text("not dependencies")
    for label,dep,success in [("bad",bad,False),("good",stage,True)]:
        dest=d/label;dest.mkdir(exist_ok=True)
        if label=="bad":dest=d/"invalid-package";dest.mkdir()
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(dest)
        root=dest/"ESTUDIO_KIARA_RECUPERACAO_R2"
        original=hashes(root/"python_R2")
        run(root,"PREPARAR_VOZ_LOCAL.py","--dependencias",dep,"--modelo",model,success=success)
        assert hashes(root/"python_R2")==original
        assert hashes(model)==original_model
        if not success:
            assert not (root/"voz_local/deps").exists()
            assert not (root/"modelos/whisper").exists()
            run(root,"PREPARAR_VOZ_LOCAL.py","--dependencias",root,"--modelo",model,success=False)
            assert not (root/"voz_local/deps").exists()
            assert not (root/"modelos/whisper").exists()
            assert hashes(root/"python_R2")==original
            continue
        assert hashes(root/"modelos/whisper")==original_model
        assert (root/"voz_local/deps/_kiara_voice_ready.json").is_file()
        run(root,"PREPARAR_VOZ_LOCAL.py")
        assert hashes(root/"modelos/whisper")==original_model
        assert hashes(root/"python_R2")==original
        print(run(root,"-c","from kiara3.capture import capture_status; from kiara3.build_identity import verify_package; from pathlib import Path; verify_package(Path.cwd()); s=capture_status()['audio']; assert s['package'] and s['model_files'] and not s['validated']; print('SIDECAR_IMPORTS_PASS; placeholder only; inference not tested')"))
    print("CORE_HASHES_PRESERVED, BAD_STAGE_REJECTED, MODEL_COPY_AND_REUSE_PASS",flush=True)
