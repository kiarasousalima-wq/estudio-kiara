"""Prepare optional voice packages and reuse an existing local Whisper model.
Run only with the selected Kiara installation closed. No implicit downloads.
"""
from pathlib import Path
from contextlib import closing
import argparse, hashlib, json, os, shutil, stat, struct, subprocess, sys, tempfile
from kiara3.build_identity import verify_package, bind_guard, PORT
from kiara3.voice_optional import READY

ROOT = Path(__file__).resolve().parent
FILES = ("model.bin","config.json","tokenizer.json","vocabulary.txt")

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def model_ok(path):
    return all((path/n).is_file() and (path/n).stat().st_size>0 for n in FILES)

def local_tree(source, destination):
    source=Path(source).resolve(strict=True)
    if destination.resolve().is_relative_to(source):
        raise ValueError("A origem de dependências não pode conter o destino.")
    if not source.is_dir():
        raise ValueError("Selecione uma pasta de dependências preparada.")
    destination.mkdir()
    count=0
    for current, dirs, files in os.walk(source,followlinks=False):
        current=Path(current)
        for name in dirs+files:
            p=current/name
            info=p.lstat()
            if p.is_symlink() or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0):
                raise ValueError("Dependências não podem conter links ou junções.")
        dirs[:]=[n for n in dirs if n!="__pycache__"]
        for name in files:
            if name==READY or name.endswith(".pyc"):
                continue
            src=current/name
            if not src.is_file():
                raise ValueError("Arquivo de dependência inválido.")
            dst=destination/src.relative_to(source)
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dst)
            count+=1
    if not count:
        raise ValueError("Pasta de dependências vazia.")
    return count

def probe(root, directory):
    exe=root/"python_R2"/"python.exe"
    if not exe.is_file():
        raise ValueError("Python portátil ausente.")
    code="""import sys, struct, json
from pathlib import Path
assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8
sys.path.append(sys.argv[1])
import PIL, av, numpy, ctranslate2, faster_whisper
roots=[Path(sys.argv[1]).resolve(),Path(sys.executable).resolve().parent]
for module in (PIL,av,numpy,ctranslate2,faster_whisper):
    path=Path(module.__file__).resolve()
    assert any(path.is_relative_to(root) for root in roots), module.__name__
print('KIARA_VOICE_PROBE_OK')
"""
    env={k:v for k,v in os.environ.items() if k not in ("PYTHONHOME","PYTHONPATH")}
    r=subprocess.run([str(exe),"-E","-s","-X","utf8","-c",code,str(directory)],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
    if r.returncode or b"KIARA_VOICE_PROBE_OK" not in r.stdout:
        raise ValueError("O Python portátil não conseguiu importar todas as dependências locais.")

def prepare(root, staged=None, model_source=None, check=probe):
    root=Path(root).resolve()
    verify_package(root)
    guard=bind_guard(PORT,recovery=True)
    installed=[]
    try:
        side=root/"voz_local"
        deps=side/"deps"
        models=root/"modelos"
        model=models/"whisper"
        if side.resolve()!=side or models.resolve()!=models or deps.resolve()!=deps or model.resolve()!=model:
            raise ValueError("Destinos locais não podem ser redirecionados.")
        if model.exists() and not model_ok(model):
            raise ValueError("Modelo local incompleto; preserve-o e revise a pasta antes de preparar.")
        if not model.exists() and (not model_source or not model_ok(Path(model_source))):
            raise ValueError("Selecione a pasta do modelo local já utilizado. Nenhum modelo será baixado.")
        if deps.exists():
            marker=json.loads((deps/READY).read_text(encoding="utf-8"))
            if marker.get("format")!=1 or marker.get("python")!=[3,12] or marker.get("bits")!=64:
                raise ValueError("Dependências existentes sem preparação reconhecida; não serão sobrescritas.")
            check(root,deps)
        elif not staged:
            raise ValueError("Forneça dependências preparadas ou solicite sua instalação explicitamente.")
        side.mkdir(exist_ok=True)
        models.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".preparar-",dir=root) as td:
            temp=Path(td)
            if not deps.exists():
                candidate=temp/"deps"
                count=local_tree(staged,candidate)
                check(root,candidate)
                (candidate/READY).write_text(json.dumps({"format":1,"python":[3,12],"bits":64,"files":count}),encoding="utf-8")
            if not model.exists():
                m=temp/"model"
                m.mkdir()
                for name in FILES:
                    src=Path(model_source)/name
                    before=digest(src)
                    shutil.copy2(src,m/name)
                    if digest(m/name)!=before or digest(src)!=before:
                        raise ValueError("O modelo de origem mudou durante a cópia.")
                for name in ("config.json","tokenizer.json"):
                    json.loads((m/name).read_text(encoding="utf-8"))
                os.rename(m,model)
                installed.append(model)
            if not deps.exists():
                os.rename(candidate,deps)
                installed.append(deps)
            verify_package(root)
            check(root,deps)
        return {"dependencies":"imports_verified","model":"local_files_present","inference":"not_tested","core":"unchanged"}
    except BaseException:
        for path in reversed(installed):
            shutil.rmtree(path,ignore_errors=True)
        raise
    finally:
        guard.close()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modelo",type=Path)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--dependencias",type=Path)
    group.add_argument("--wheelhouse",type=Path)
    group.add_argument("--baixar-dependencias",action="store_true")
    args=ap.parse_args()
    # A chosen wheelhouse or explicit download is the only way pip is invoked.
    try:
        with tempfile.TemporaryDirectory(prefix="kiara-deps-") as temp:
            staged=args.dependencias
            if args.wheelhouse or args.baixar_dependencias:
                verify_package(ROOT)
                staged=Path(temp)/"deps"
                cmd=["py","-3.12","-m","pip","install","--only-binary=:all:","--no-compile","--target",str(staged),"-r",str(ROOT/"requirements-capture.txt")]
                if args.wheelhouse:
                    cmd+=["--no-index","--find-links",str(args.wheelhouse.resolve(strict=True))]
                env={k:v for k,v in os.environ.items() if k not in ("PYTHONHOME","PYTHONPATH")}
                subprocess.run(cmd,check=True,env=env)
            result=prepare(ROOT,staged,args.modelo)
            print(json.dumps(result,ensure_ascii=False))
            print("Dependências verificadas. Abra a Kiara e use Testar reconhecimento; presença do modelo não comprova inferência.")
    except (OSError,ValueError,subprocess.SubprocessError,RuntimeError) as e:
        print("Preparação recusada:",type(e).__name__,str(e))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
