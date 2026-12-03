"""V13 selective, one-time migration from a closed V11/V12 portable folder.
Old files are never deleted or executed. No old executable, credentials or environment.
"""
import argparse
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from kiara3.build_identity import legacy_guards,bind_guard,PORT
from kiara3.core import ANIMAL_IMAGES
from kiara3.production_settings import MUSIC_ID,validate
from kiara3.storage import Store

ROOT=Path(__file__).resolve().parent
MODEL_FILES=("model.bin","config.json","tokenizer.json","vocabulary.txt","vocabulary.json","preprocessor_config.json")
MEDIA_SUFFIXES={".png",".jpg",".jpeg",".webp",".mp4",".webm",".wav",".mp3",".ogg"}

def plain(path,root):
    path=Path(path)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Arquivo fora da pasta escolhida.")
    current=path
    while current!=root.parent:
        if current.is_symlink() or getattr(current,"is_junction",lambda:False)():
            raise ValueError("Links ou junções não são aceitos na migração.")
        if current==root:
            break
        current=current.parent
    return path

def read_json(path):
    with path.open("rb") as f:
        raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Configuração muito grande.")
    data=json.loads(raw)
    if type(data) is not dict:
        raise ValueError("Configuração inválida.")
    return data

def migrate(source,target):
    source,target=Path(source).absolute(),Path(target).absolute()
    if source.resolve()==target.resolve() or source.resolve().is_relative_to(target.resolve()) or target.resolve().is_relative_to(source.resolve()):
        raise ValueError("As pastas antiga e nova devem ser independentes.")
    old=read_json(plain(source/"VERSAO3.json",source))
    if old.get("product")!="estudio-kiara-3" or old.get("sequence") not in (11,12):
        raise ValueError("Migração disponível apenas para a linha PC V11/V12 verificada.")
    release=read_json(plain(target/"IDENTIDADE_V13.json",target))
    if release.get("release")!="KIARA-PC-V13":
        raise ValueError("Destino não identificado como V13.")
    if any((target/p).exists() for p in ("dados","modelos","MIGRACAO_V13.json")):
        raise ValueError("V13 já iniciada ou migrada. Não sobrescreva dados; use uma pasta nova.")
    base=read_json(plain(target/"config.json",target))
    previous=read_json(plain(source/"config.json",source))
    # Preserve only recognized schedule/source settings, never OBS password/map,
    # environment, executable paths, old mobile identity or update configuration.
    for key in ("agenda","schedule_source","schedule_initialized","schedule_revision"):
        if key in previous:
            base[key]=previous[key]
    from kiara3.calendar import expand_calendar
    expand_calendar(base.get("agenda",{}),datetime.now().date())
    source_db=plain(source/"dados/kiara.sqlite3",source)
    if not source_db.is_file():
        raise ValueError("Banco de origem não encontrado. Nenhum dado foi alterado.")
    staged_files={}
    original_config=(target/"config.json").read_bytes()
    with tempfile.TemporaryDirectory(prefix=".migracao-v13-",dir=target) as temp:
        stage=Path(temp)
        def copy(relative):
            src=plain(source/relative,source)
            if not src.is_file():
                return
            dst=stage/relative
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dst)
            staged_files[relative]=dst
        db=stage/"dados/kiara.sqlite3"
        db.parent.mkdir(parents=True)
        # Even SQLite read-only mode may create WAL/SHM files in the source.
        # Copy the closed database and any existing WAL first; open only the copy.
        # The startup guard covers known old Kiara ports, and the operator must
        # close other/custom versions before migrating.
        wal=plain(source_db.with_name(source_db.name+"-wal"),source)
        def stamps():
            return [(p.stat().st_size,p.stat().st_mtime_ns) if p.is_file() else None for p in (source_db,wal)]
        before=stamps()
        snapshot=stage/"snapshot.sqlite3"
        shutil.copy2(source_db,snapshot)
        if before[1] is not None:
            shutil.copy2(wal,snapshot.with_name(snapshot.name+"-wal"))
        if stamps()!=before:
            raise ValueError("Banco de origem mudou durante a cópia. Feche a instalação antiga.")
        with closing(sqlite3.connect(snapshot)) as src, closing(sqlite3.connect(db)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Banco copiado não passou na verificação.")
        store=Store(db)
        try:
            store.set_setting("hold",True)
        finally:
            store.close()
        staged_files["dados/kiara.sqlite3"]=db
        production=plain(source/"dados/production.json",source)
        if production.is_file():
            validate(read_json(production))
            copy("dados/production.json")
        for path in (source/"dados/music").glob("*"):
            if MUSIC_ID.fullmatch(path.name):
                copy("dados/music/"+path.name)
        for tree in ("kiara3/static/assets","kiara3/static/media"):
            for path in (source/tree).glob("*"):
                if path.suffix.lower() in MEDIA_SUFFIXES and path.is_file():
                    # Bundled official effects remain authoritative; import only
                    # missing private assets. Existing file is not overwritten.
                    rel=tree+"/"+path.name
                    if not (target/rel).exists():
                        copy(rel)
        for name in MODEL_FILES:
            copy("modelos/whisper/"+name)
        # No stale OBS credential or Mobile trust copied. New pairing mandatory.
        missing=[name for name in (*ANIMAL_IMAGES,"kiara_espera") if not (target/"kiara3/static/assets"/(name+".png")).exists() and "kiara3/static/assets/"+name+".png" not in staged_files]
        if missing:
            raise ValueError("Faltam imagens aprovadas na origem. Nenhuma migração aplicada: "+", ".join(missing))
        written=[]
        report={"release":"KIARA-PC-V13","source_sequence":old["sequence"],"files":sorted(staged_files),"hold":True,"new_pairing_required":True,"obs_reconfiguration_required":True}
        try:
            for rel,staged in sorted(staged_files.items()):
                dst=plain(target/rel,target)
                if dst.exists():
                    raise ValueError("Destino já contém arquivo de dados.")
                dst.parent.mkdir(parents=True,exist_ok=True)
                staged.replace(dst)
                written.append(dst)
            (stage/"config.json").write_text(json.dumps(base,ensure_ascii=False,indent=2),encoding="utf-8")
            (stage/"config.json").replace(target/"config.json")
            (stage/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            (stage/"report.json").replace(target/"MIGRACAO_V13.json")
        except BaseException:
            (target/"config.json").write_bytes(original_config)
            for dst in reversed(written):
                dst.unlink(missing_ok=True)
            for directory in (target/"dados",target/"modelos"):
                if directory.exists():
                    for sub in sorted(directory.rglob("*"),key=lambda p:len(p.parts),reverse=True):
                        if sub.is_dir() and not any(sub.iterdir()):
                            sub.rmdir()
                    if not any(directory.iterdir()):directory.rmdir()
            raise
    return report

def main():
    parser=argparse.ArgumentParser(description="Migrar dados e mídias para a V13 limpa.")
    parser.add_argument("source",nargs="?")
    args=parser.parse_args()
    source=args.source or input("Cole o caminho da pasta antiga V11/V12 (não o arquivo .bat): ").strip().strip('"')
    if not source:
        raise SystemExit("Pasta não informada.")
    with legacy_guards():
        with closing(bind_guard(PORT)):
            report=migrate(source,ROOT)
    print("Migração concluída. A pasta antiga permanece intacta. Arquivos migrados:",len(report["files"]))
    print("Abra INICIAR_KIARA_V13.bat, configure OBS e faça novo pareamento. A saída começa em pausa.")

if __name__=="__main__":
    main()
