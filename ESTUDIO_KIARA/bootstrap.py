"""Installation and diagnostic entry point; uses only the Python standard library."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import venv
import uuid
import startup_g as startup

ROOT = Path(__file__).resolve().parent
PINS = {'fastapi':'0.128.2','uvicorn':'0.48.0','pydantic':'2.13.5','websocket-client':'1.9.0','pypdf':'6.21.4'}

def supported_python(version):
    return version[0]==3 and 10<=version[1]<=13

def check_files(root):
    root=Path(root).resolve()
    manifest=json.loads((root/'MANIFESTO.json').read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or not manifest: raise ValueError('Manifesto inválido.')
    issues=[]
    for name, digest in sorted(manifest.items()):
        p=root/name
        if not p.resolve().is_relative_to(root) or p.is_symlink(): raise ValueError('Caminho inválido no manifesto.')
        if not p.is_file(): issues.append('Ausente: '+name)
        elif hashlib.sha256(p.read_bytes()).hexdigest()!=digest: issues.append('Alterado: '+name)
    return issues

def dependency_issues(versions):
    issues=[f'{n}: esperado {v}, encontrado {versions.get(n,"ausente")}' for n,v in PINS.items() if versions.get(n)!=v]
    pillow=versions.get('Pillow','')
    try: ok=11<=int(pillow.split('.')[0])<13
    except (ValueError,AttributeError): ok=False
    if not ok: issues.append(f'Pillow: esperado >=11,<13, encontrado {pillow or "ausente"}')
    return issues

def current_versions():
    versions={}
    for name in [*PINS,'Pillow']:
        try: versions[name]=metadata.version(name)
        except metadata.PackageNotFoundError: pass
    return versions

def venv_python(root):
    return root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

def report():
    issues=check_files(ROOT)
    print('Python:',sys.version.split()[0]); print('Pasta:',ROOT)
    print('Integridade:', 'OK' if not issues else '; '.join(issues))
    print('Espaço livre (MiB):',shutil.disk_usage(ROOT).free//(1024*1024))
    print('Dependências deste interpretador:', '; '.join(dependency_issues(current_versions())) or 'OK')
    for tool in ('ffmpeg','ffprobe','tesseract'):
        found=shutil.which(tool)
        if not found and tool=='tesseract':
            for key in ('ProgramFiles','ProgramFiles(x86)'):
                p=Path(os.environ.get(key,''))/'Tesseract-OCR'/'tesseract.exe'
                if os.environ.get(key) and p.is_file(): found=str(p);break
        print(tool+':',found or 'não encontrado (opcional)')
    print('Modelo de voz:', 'arquivo presente; não validado' if (ROOT/'modelos/whisper/model.bin').is_file() else 'não instalado')
    with socket.socket() as s:
        s.settimeout(.3); occupied=s.connect_ex(('127.0.0.1',18900))==0
    print('Porta 18900:', 'em uso; feche o programa anterior' if occupied else 'sem conexão ativa detectada')
    print('OBS real e fontes externas: não validados por este diagnóstico.')
    return int(bool(issues))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--diagnostico',action='store_true');parser.add_argument('--interno',action='store_true',help=argparse.SUPPRESS);args=parser.parse_args()
    if args.diagnostico:return report()
    if not supported_python(sys.version_info):
        startup.record(ROOT,'python','falha','python_nao_validado')
        print('Este pacote exige Python 3.10 a 3.13; recomendamos 3.13. Instale sem remover sua versão atual.');return 1
    startup.record(ROOT,'integridade','em_andamento')
    issues=check_files(ROOT)
    if issues: raise RuntimeError('Integridade falhou:\n'+'\n'.join(issues)+'\nExtraia novamente o ZIP original em outra pasta.')
    if not args.interno:
        startup.record(ROOT,'ambiente_virtual','em_andamento')
        exe=venv_python(ROOT)
        if not exe.is_file():
            print('Preparando ambiente local...',flush=True);venv.EnvBuilder(with_pip=True).create(ROOT/'.venv')
        code=subprocess.call([str(exe),str(ROOT/'bootstrap.py'),'--interno'],cwd=ROOT)
        if code and startup.read_status(ROOT).get('stage')=='ambiente_virtual':startup.record(ROOT,'ambiente_virtual','falha','servidor_encerrado',code)
        return code
    if sys.prefix==sys.base_prefix: raise RuntimeError('Ambiente virtual ausente.')
    startup.record(ROOT,'dependencias','em_andamento')
    issues=dependency_issues(current_versions())
    if issues:
        print('Instalando dependências no ambiente privado. Internet necessária.',flush=True)
        subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','-r',str(ROOT/'requirements.txt')],check=True,cwd=ROOT)
    if dependency_issues(current_versions()):raise RuntimeError('Versões de dependências incompatíveis após instalação.')
    startup.record(ROOT,'pip_check','em_andamento')
    subprocess.run([sys.executable,'-m','pip','check'],check=True,cwd=ROOT)
    startup.record(ROOT,'importacoes','em_andamento')
    subprocess.run([sys.executable,'-c','import fastapi, uvicorn, pydantic, PIL, websocket, pypdf'],check=True,cwd=ROOT)
    return launch_server(ROOT)

def launch_server(root, *, db=None, open_browser=True):
    root=Path(root)
    startup.record(root,'porta','em_andamento')
    if not startup.port_available():
        startup.record(root,'porta','falha','porta_ocupada');print('Porta 18900 em uso. Feche a versão anterior. Nenhum processo foi encerrado.');return 1
    token=uuid.uuid4().hex
    env={**os.environ,'KIARA_STARTUP_TOKEN':token,'KIARA_NO_BROWSER':'1'}
    if db is not None:env['KIARA_DB']=str(db)
    startup.record(root,'servidor','em_andamento')
    print('Iniciando servidor e aguardando resposta HTTP...',flush=True)
    with (root/'INICIALIZACAO_G.log').open('w',encoding='utf-8') as log:
        child=subprocess.Popen([sys.executable,str(root/'app.py')],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            outcome,code=startup.wait_ready(child,lambda:startup.ready(token))
            if outcome!='pronto':
                startup.record(root,'servidor','falha',outcome,code)
                print('Servidor não ficou pronto. Execute VALIDAR_WINDOWS_OBS.bat. Log local: INICIALIZACAO_G.log',flush=True);return 1
            startup.record(root,'pronto','ok')
            print('Central pronta: http://127.0.0.1:18900/controle. Mantenha esta janela aberta.',flush=True)
            if open_browser:
                import webbrowser
                try:webbrowser.open('http://127.0.0.1:18900/controle')
                except Exception:pass
            code=child.wait()
            startup.record(root,'encerrado','encerrado' if code==0 else 'falha','' if code==0 else 'servidor_encerrado',code)
            return code
        except KeyboardInterrupt:
            startup.record(root,'encerrado','encerrado','KeyboardInterrupt');return 0
        finally:
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=8)
                except subprocess.TimeoutExpired:child.kill();child.wait()

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as e:
        previous=startup.read_status(ROOT)
        try:startup.record(ROOT,previous.get('stage','python'),'falha',type(e).__name__,getattr(e,'returncode',None))
        except OSError:pass
        print('Falha de inicialização:',e,file=sys.stderr);sys.exit(1)
    except KeyboardInterrupt: sys.exit(0)
