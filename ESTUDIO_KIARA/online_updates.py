"""Check a GitHub release and install it beside the current local package."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
from urllib.request import Request, urlopen
import zipfile

import recovery

PRODUCT='estudio-kiara'
DEFAULT_REPO='kiarasousalima-wq/estudio-kiara'
MAX_ZIP=32*1024*1024
MAX_UNPACKED=160*1024*1024
ROOT=Path(__file__).resolve().parent
REPO_RE=re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}\Z')
HEX_RE=re.compile(r'[0-9a-f]{64}\Z')

class UpdateError(Exception): pass

def validate_repo(repo):
    if not isinstance(repo,str) or not REPO_RE.fullmatch(repo) or '..' in repo:
        raise UpdateError('Informe owner/repo de um repositório GitHub público.')
    return repo

def version(root=ROOT):
    try: info=json.loads((Path(root)/'VERSAO.json').read_text(encoding='utf-8'))
    except (OSError,ValueError) as exc: raise UpdateError('Arquivo VERSAO.json ausente ou inválido.') from exc
    seq=info.get('sequence') if isinstance(info,dict) else None
    if not isinstance(info,dict) or info.get('product')!=PRODUCT or type(seq) is not int or seq<1:
        raise UpdateError('Identificação de versão incompatível.')
    return seq

def read_channel(root=ROOT):
    path=Path(root)/'dados'/'update_channel.json'
    if not path.exists(): return DEFAULT_REPO
    try: value=json.loads(path.read_text(encoding='utf-8'))['repository']
    except (OSError,ValueError,KeyError,TypeError) as exc: raise UpdateError('Canal de atualização inválido.') from exc
    return validate_repo(value)

def save_channel(root,repo):
    repo=validate_repo(repo)
    folder=Path(root)/'dados';folder.mkdir(parents=True,exist_ok=True)
    target=folder/'update_channel.json'
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=folder,prefix='.channel-',delete=False) as out:
        tmp=Path(out.name);json.dump({'repository':repo},out);out.write('\n')
    tmp.replace(target)
    return repo

def parse_release(payload,repo,current_sequence):
    repo=validate_repo(repo)
    if not isinstance(payload,dict) or payload.get('draft') or payload.get('prerelease'):
        raise UpdateError('Release ausente, rascunho ou prévia.')
    tag=payload.get('tag_name','')
    match=re.fullmatch(r'kiara-v([1-9][0-9]*)',tag) if isinstance(tag,str) else None
    if not match: raise UpdateError('Tag de versão incompatível.')
    seq=int(match[1]);name=f'ESTUDIO_KIARA_V{seq}.zip'
    if seq<=current_sequence:return {'available':False,'current':current_sequence,'latest':seq}
    assets=[a for a in payload.get('assets',[]) if isinstance(a,dict) and a.get('name')==name]
    if len(assets)!=1: raise UpdateError('ZIP único da versão não encontrado.')
    asset=assets[0]
    digest=asset.get('digest','')
    size=asset.get('size')
    url=asset.get('browser_download_url')
    expected=f'https://github.com/{repo}/releases/download/{tag}/{name}'
    if not isinstance(digest,str) or not digest.startswith('sha256:') or not HEX_RE.fullmatch(digest[7:]):
        raise UpdateError('Release sem digest SHA-256 verificável.')
    if type(size) is not int or not 0<size<=MAX_ZIP: raise UpdateError('Tamanho do ZIP fora do limite.')
    if url!=expected: raise UpdateError('Endereço do ZIP não pertence ao canal configurado.')
    return {'available':True,'current':current_sequence,'latest':seq,'name':name,
            'sha256':digest[7:],'bytes':size,'url':url,'repository':repo}

def fetch_release(repo,current_sequence):
    repo=validate_repo(repo)
    url=f'https://api.github.com/repos/{repo}/releases/latest'
    request=Request(url,headers={'Accept':'application/vnd.github+json','User-Agent':'Estudio-Kiara-Updater'})
    try:
        with urlopen(request,timeout=8) as response:
            raw=response.read(1024*1024+1)
        if len(raw)>1024*1024: raise UpdateError('Metadados da release acima do limite.')
        return parse_release(json.loads(raw),repo,current_sequence)
    except (OSError,ValueError) as exc:
        if isinstance(exc,UpdateError): raise
        raise UpdateError('Não foi possível consultar o GitHub agora.') from exc

def download_asset(release,target):
    if not release.get('available'): raise UpdateError('Nenhuma versão nova para baixar.')
    request=Request(release['url'],headers={'User-Agent':'Estudio-Kiara-Updater'})
    h=hashlib.sha256();total=0
    try:
        with urlopen(request,timeout=30) as response, open(target,'wb') as out:
            while block:=response.read(1024*1024):
                total+=len(block)
                if total>MAX_ZIP: raise UpdateError('Download acima do limite de 32 MiB.')
                h.update(block);out.write(block)
    except OSError as exc: raise UpdateError('Falha ao baixar a versão.') from exc
    if total!=release['bytes'] or h.hexdigest()!=release['sha256']:
        raise UpdateError('Tamanho ou SHA-256 do download divergente.')
    return Path(target)

def _archive_files(z):
    names=set();files=set();total=0
    for info in z.infolist():
        name=info.filename
        if '\\' in name or not name.startswith('ESTUDIO_KIARA/') or name in names:
            raise UpdateError('ZIP contém caminho duplicado ou fora da pasta do Estúdio.')
        names.add(name)
        parts=PurePosixPath(name).parts
        if any(p in ('..','.') for p in parts) or len(parts)<2:
            raise UpdateError('ZIP contém caminho inválido.')
        relative=PurePosixPath(*parts[1:])
        if relative.parts[0] in ('dados','.venv'):
            raise UpdateError('ZIP tentou substituir dados ou dependências locais.')
        mode=(info.external_attr>>16)&0o170000
        if mode==stat.S_IFLNK: raise UpdateError('ZIP contém link simbólico.')
        if info.is_dir(): continue
        total+=info.file_size
        if total>MAX_UNPACKED: raise UpdateError('ZIP descompactado acima do limite.')
        files.add(relative.as_posix())
    return files

def verify_archive(path,expected_sequence,expected_digest):
    path=Path(path)
    if not HEX_RE.fullmatch(expected_digest): raise UpdateError('Digest esperado inválido.')
    if not path.is_file() or path.stat().st_size>MAX_ZIP: raise UpdateError('ZIP ausente ou acima do limite.')
    h=hashlib.sha256()
    with path.open('rb') as f:
        while block:=f.read(1024*1024):h.update(block)
    if h.hexdigest()!=expected_digest: raise UpdateError('SHA-256 do ZIP divergente.')
    try:
        with zipfile.ZipFile(path) as z:
            files=_archive_files(z)
            if 'MANIFESTO.json' not in files or 'VERSAO.json' not in files or 'bootstrap.py' not in files:
                raise UpdateError('Pacote sem arquivos essenciais.')
            manifest=json.loads(z.read('ESTUDIO_KIARA/MANIFESTO.json'))
            info=json.loads(z.read('ESTUDIO_KIARA/VERSAO.json'))
            if not isinstance(manifest,dict) or set(manifest)!=files-{'MANIFESTO.json'}:
                raise UpdateError('Manifesto incompleto ou com arquivos extras.')
            if info!={'product':PRODUCT,'sequence':expected_sequence}:
                raise UpdateError('Versão interna do ZIP não corresponde à release.')
            for name,digest in manifest.items():
                if not isinstance(digest,str) or not HEX_RE.fullmatch(digest): raise UpdateError('Hash interno inválido.')
                stream=z.open('ESTUDIO_KIARA/'+name)
                h=hashlib.sha256()
                with stream:
                    while block:=stream.read(1024*1024):h.update(block)
                if h.hexdigest()!=digest: raise UpdateError('Arquivo interno alterado: '+name)
            if z.testzip(): raise UpdateError('CRC do ZIP inválido.')
            return info
    except (zipfile.BadZipFile,KeyError,ValueError) as exc:
        if isinstance(exc,UpdateError): raise
        raise UpdateError('ZIP ou manifesto inválido.') from exc

def build_public_release(root,output_dir):
    """Create a code-only asset; user media and local reports never enter it."""
    root=Path(root).resolve();sequence=version(root)
    try: original=json.loads((root/'MANIFESTO.json').read_text(encoding='utf-8'))
    except (OSError,ValueError) as exc: raise UpdateError('Manifesto da instalação ausente ou inválido.') from exc
    if not isinstance(original,dict): raise UpdateError('Manifesto da instalação inválido.')
    included={}
    for name,digest in original.items():
        if not isinstance(name,str) or name.startswith('/') or '\\' in name or '..' in PurePosixPath(name).parts:
            raise UpdateError('Caminho inválido no manifesto.')
        path=root/name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise UpdateError('Arquivo do manifesto ausente ou externo: '+name)
        if not isinstance(digest,str) or not HEX_RE.fullmatch(digest) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise UpdateError('Arquivo alterado no manifesto: '+name)
        if name.startswith(('web/assets/','modelos/','tests/','docs/','dados/','.venv/')):
            continue
        program_file=(Path(name).suffix in ('.py','.js','.css','.html','.bat') or
                      name in ('VERSAO.json','requirements.txt','requirements-voz.txt'))
        if not program_file:
            continue
        included[name]=digest
    if not {'app.py','bootstrap.py','VERSAO.json'}<=included.keys():
        raise UpdateError('Arquivos essenciais ausentes para release.')
    folder=Path(output_dir);folder.mkdir(parents=True,exist_ok=True)
    target=folder/f'ESTUDIO_KIARA_V{sequence}.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(included): z.write(root/name,'ESTUDIO_KIARA/'+name)
        z.writestr('ESTUDIO_KIARA/MANIFESTO.json',json.dumps(included,sort_keys=True,ensure_ascii=False,indent=2)+'\n')
    h=hashlib.sha256(target.read_bytes()).hexdigest()
    verify_archive(target,sequence,h)
    return target

@contextmanager
def require_stopped(root):
    root=Path(root)
    custom=os.environ.get('KIARA_DB')
    if custom and Path(custom).resolve()!=(root/'dados'/'estudio.sqlite').resolve():
        raise UpdateError('Banco personalizado exige migração manual antes de atualizar.')
    try:
        with recovery.instance_lock(root/'dados'/'estudio.sqlite'), recovery.reserve_port(18900):
            yield
    except recovery.RecoveryError as exc: raise UpdateError(str(exc)) from exc

def install_archive(current_root,archive,sequence,digest,*,stopped=require_stopped):
    current=Path(current_root).resolve()
    if sequence<=version(current): raise UpdateError('A release não é mais nova que a instalação atual.')
    verify_archive(archive,sequence,digest)
    target=current.parent/f'ESTUDIO_KIARA_V{sequence}'
    with stopped(current):
        if target.exists(): raise UpdateError('A pasta da nova versão já existe.')
        stage=Path(tempfile.mkdtemp(prefix='.kiara-update-',dir=current.parent))
        try:
            program=stage/'ESTUDIO_KIARA';program.mkdir()
            with zipfile.ZipFile(archive) as z:
                for item in z.infolist():
                    if item.is_dir(): continue
                    out=program/PurePosixPath(item.filename).relative_to('ESTUDIO_KIARA')
                    out.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(item) as src,out.open('wb') as dst: shutil.copyfileobj(src,dst)
            data=current/'dados'
            if data.exists():
                if any(p.is_symlink() for p in data.rglob('*')): raise UpdateError('Pasta dados contém link simbólico; cópia bloqueada.')
                shutil.copytree(data,program/'dados')
            for private_folder in ('web/assets','modelos'):
                source_root=current/private_folder
                if not source_root.exists(): continue
                if any(p.is_symlink() for p in source_root.rglob('*')):
                    raise UpdateError('Pasta de mídias ou modelos contém link simbólico; cópia bloqueada.')
                for source in source_root.rglob('*'):
                    if not source.is_file(): continue
                    destination=program/private_folder/source.relative_to(source_root)
                    if not destination.exists():
                        destination.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copy2(source,destination)
            if version(program)!=sequence: raise UpdateError('Versão extraída divergente.')
            if target.exists(): raise UpdateError('A pasta da nova versão já existe.')
            program.rename(target)
            return target
        except OSError as exc: raise UpdateError('Instalação interrompida; versão antiga preservada.') from exc
        finally: shutil.rmtree(stage,ignore_errors=True)

def main(argv=None):
    parser=argparse.ArgumentParser(description='Atualizações online do Estúdio Kiara')
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',action='store_true');group.add_argument('--install',action='store_true')
    group.add_argument('--configure',metavar='OWNER/REPO')
    group.add_argument('--build-public',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.build_public:
            print('ZIP público:',build_public_release(ROOT,ROOT.parent/'publicacao'));return 0
        if args.configure:
            print('Canal configurado:',save_channel(ROOT,args.configure));return 0
        repo=read_channel(ROOT)
        if not repo: raise UpdateError('Canal não configurado. Informe o repositório na central ou use --configure owner/repo.')
        release=fetch_release(repo,version(ROOT))
        if not release['available']:
            print('A versão instalada já é a mais recente do canal.');return 0
        print('Nova versão disponível:',release['latest'])
        if args.check:return 0
        with tempfile.TemporaryDirectory(prefix='kiara-download-') as folder:
            archive=download_asset(release,Path(folder)/release['name'])
            target=install_archive(ROOT,archive,release['latest'],release['sha256'])
        print('Instalada em:',target)
        print('Abra ABRIR_ESTUDIO_KIARA.bat na nova pasta. A instalação anterior permanece disponível.')
        return 0
    except UpdateError as exc:
        print('Atualização não aplicada:',exc);return 1

if __name__=='__main__': raise SystemExit(main())
