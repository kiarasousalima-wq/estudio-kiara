"""Offline portable copy of local data, not an in-place restore."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, sqlite3, stat, tempfile, uuid, zipfile
from recovery import RecoveryError, instance_lock, validate, set_emergency

DB='estudio.sqlite'
DIRS=('animais','audio','entrada')
MANIFEST='KIARA-COPIA.json'
LIMIT=20*1024**3
BLOCK=1024**2


def safe_name(name):
    parts=name.split('/')
    if any(not x or x in ('.','..') or x.endswith(('.', ' ')) or re.search(r'[<>:"\\|?*\x00-\x1f]',x) or x.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in parts):
        raise RecoveryError('Caminho incompatível ou inseguro na cópia.')
    if name!=DB and (len(parts)<2 or parts[0] not in DIRS):
        raise RecoveryError('Arquivo fora do escopo da cópia.')
    return name


def plain(p):
    if p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&0x400:
        raise RecoveryError('Links ou pontos de junção não são incluídos.')


def walk(folder):
    plain(folder)
    if not folder.is_dir(): raise RecoveryError('Pasta de dados inválida.')
    for p in sorted(folder.iterdir()):
        plain(p)
        if p.is_dir(): yield from walk(p)
        elif p.is_file(): yield p
        else: raise RecoveryError('Tipo de arquivo não suportado.')


def transfer(src,dst):
    h=hashlib.sha256(); size=0
    while chunk:=src.read(BLOCK):
        size+=len(chunk)
        if size>LIMIT: raise RecoveryError('Arquivo excede o limite da cópia.')
        h.update(chunk); dst.write(chunk)
    return {'bytes':size,'sha256':h.hexdigest()}


def create(data,archive):
    data=Path(data).resolve(); archive=Path(archive).absolute(); db=data/DB
    if archive.exists() or archive.is_symlink() or archive.resolve().is_relative_to(data) or not db.is_file():
        raise RecoveryError('Escolha um ZIP novo fora de dados; banco deve existir.')
    plain(db); archive.parent.mkdir(parents=True,exist_ok=True)
    try:
        with instance_lock(db), tempfile.TemporaryDirectory(dir=archive.parent,prefix='.kiara-copia-') as work:
            work=Path(work); snap=work/DB
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(snap)) as dst:
                src.backup(dst); validate(dst)
            files=[(DB,snap)]
            for directory in DIRS:
                root=data/directory
                if root.exists() or root.is_symlink(): files.extend((p.relative_to(data).as_posix(),p) for p in walk(root))
            names=[safe_name(n) for n,_ in files]
            if len(set(n.casefold() for n in names))!=len(names): raise RecoveryError('Nomes de arquivos incompatíveis.')
            total=sum(p.stat().st_size for _,p in files)
            if total>LIMIT or shutil.disk_usage(work).free<total+16*1024**2: raise RecoveryError('Espaço insuficiente ou cópia acima de 20 GiB.')
            entries={}; tmp=work/'copy.zip'
            with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,allowZip64=True) as z:
                for name,p in files:
                    with p.open('rb') as src,z.open(name,'w',force_zip64=True) as dst: entries[name]=transfer(src,dst)
                z.writestr(MANIFEST,json.dumps({'version':1,'files':entries},ensure_ascii=False))
            with zipfile.ZipFile(tmp) as z:
                if z.testzip() is not None: raise RecoveryError('ZIP com falha de leitura.')
            # Reserve without overwriting an existing backup.
            try:
                with archive.open('xb') as out, tmp.open('rb') as inp:
                    try: shutil.copyfileobj(inp,out,BLOCK)
                    except BaseException: out.close(); archive.unlink(missing_ok=True); raise
            except FileExistsError as e: raise RecoveryError('A cópia já existe.') from e
    except (OSError,sqlite3.Error,zipfile.BadZipFile) as e: raise RecoveryError('Não foi possível criar a cópia; preserve os dados originais.') from e
    return archive


def recover(archive,target):
    archive=Path(archive).resolve(); target=Path(target).absolute()
    if target.exists() or target.is_symlink(): raise RecoveryError('A pasta de recuperação precisa ser nova.')
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=target.parent,prefix='.kiara-recuperacao-') as temp:
            items=z.infolist(); names=[i.filename for i in items]
            if len(set(n.casefold() for n in names))!=len(names) or MANIFEST not in names or DB not in names: raise RecoveryError('Cópia inválida ou duplicada.')
            if z.getinfo(MANIFEST).file_size>8*1024**2: raise RecoveryError('Manifesto excede o limite.')
            meta=json.loads(z.read(MANIFEST)); entries=meta['files']
            if meta['version']!=1 or not isinstance(entries,dict) or set(entries)!=set(names)-{MANIFEST}: raise RecoveryError('Manifesto não corresponde ao ZIP.')
            total=sum(i.file_size for i in items)
            if total>LIMIT or shutil.disk_usage(temp).free<total+16*1024**2: raise RecoveryError('Espaço insuficiente ou cópia acima de 20 GiB.')
            stage=Path(temp)/'dados'; stage.mkdir()
            for i in items:
                if i.filename==MANIFEST: continue
                name=safe_name(i.filename)
                if i.is_dir() or stat.S_ISLNK(i.external_attr>>16): raise RecoveryError('Arquivo não regular na cópia.')
                p=stage.joinpath(*PurePosixPath(name).parts);p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as src,p.open('xb') as dst: actual=transfer(src,dst)
                if actual!=entries[name]: raise RecoveryError('Hash ou tamanho divergente; recuperação cancelada.')
            with closing(sqlite3.connect(stage/DB)) as c:
                validate(c)
                with c: set_emergency(c,True)
            for d in DIRS: (stage/d).mkdir(exist_ok=True)
            if target.exists() or target.is_symlink(): raise RecoveryError('A pasta de recuperação já existe.')
            stage.rename(target)
    except (OSError,sqlite3.Error,zipfile.BadZipFile,ValueError,KeyError,TypeError,RuntimeError) as e: raise RecoveryError('Cópia inválida ou inacessível; dados atuais não foram alterados.') from e
    return target


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
    try:
        print('Feche o Estúdio Kiara antes de continuar. Não altere arquivos da pasta dados durante a operação.')
        choice=input('1 - Criar cópia portátil | 2 - Recuperar em pasta nova | 0 - Sair: ').strip()
        if choice=='1':
            out=root.parent/'copias_kiara'/f'kiara-{stamp}.zip'
            print('Cópia criada em:',create(root/'dados',out))
        elif choice=='2':
            source=input('Cole o caminho completo do ZIP da cópia: ').strip().strip('"')
            if not source: raise RecoveryError('Selecione um arquivo ZIP.')
            print('Dados recuperados em:',recover(source,root.parent/f'dados_recuperados-{stamp}'))
            print('Nada foi sobrescrito. Confira a pasta antes de migrar; a saída inicia em emergência.')
        elif choice!='0': raise RecoveryError('Opção inválida.')
    except RecoveryError as e: print('ERRO:',e); raise SystemExit(1)
