"""Optional local voice installation and offline smoke test. No audio uploads."""
import argparse, json, os, re, shutil, socket, tempfile, time, unicodedata
from pathlib import Path

ROOT=Path(__file__).resolve().parent
TARGET=ROOT/'modelos'/'whisper'
SAMPLE=ROOT/'modelos'/'teste'/'voz_teste.wav'
REPORT=ROOT/'RELATORIO_VOZ_G8.json'
# The official Systran small checkpoint uses CTranslate2 defaults when the
# optional preprocessor_config.json is absent. Its vocabulary.txt is required.
REQUIRED=('model.bin','config.json','tokenizer.json','vocabulary.txt')
REPO='Systran/faster-whisper-small'

def model_files_ok(path):
    return all((path/n).is_file() and (path/n).stat().st_size>0 for n in REQUIRED)

def probe(path, factory=None):
    result={'passed':False,'model_files':model_files_ok(path),'inference':False,'phrase_recognized':False,'reason':'','seconds':0}
    start=time.monotonic()
    try:
        if not result['model_files']:
            result['reason']='modelo_incompleto'; return result
        if factory is None:
            from faster_whisper import WhisperModel
            factory=WhisperModel
        model=factory(str(path),device='cpu',compute_type='int8',local_files_only=True,cpu_threads=2)
        segments,_=model.transcribe(str(SAMPLE),language='pt',beam_size=1,condition_on_previous_text=False,vad_filter=True,temperature=0)
        text=' '.join(s.text for s in segments).lower()
        text=''.join(c for c in unicodedata.normalize('NFD',text) if unicodedata.category(c)!='Mn')
        words=re.findall(r'[a-z]+',text)
        result['inference']=True
        result['phrase_recognized']=all(w in words for w in ('bom','dia','teste','audio'))
        result['passed']=result['phrase_recognized']
        result['reason']='ok' if result['passed'] else 'frase_nao_reconhecida'
    except Exception as exc:
        result['reason']=type(exc).__name__
    finally:
        result['seconds']=round(time.monotonic()-start,2)
    return result

def install_model(target, download, validate):
    target=Path(target)
    if model_files_ok(target): return 'existing'
    if target.exists() and any(p.name!='LEIA.txt' for p in target.iterdir()):
        raise ValueError('Modelo parcial existente. Preserve-o em outra pasta antes de instalar.')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.whisper-stage-',dir=target.parent) as tmp:
        stage=Path(tmp)/'model'; stage.mkdir()
        download(stage)
        if not model_files_ok(stage): raise ValueError('Download incompleto.')
        if not validate(stage): raise ValueError('Modelo baixado não passou no teste de voz.')
        # No merge into an existing model: only a packaged instruction file may exist.
        backup=Path(tmp)/'previous'
        if target.exists():
            if any(p.name!='LEIA.txt' for p in target.iterdir()): raise ValueError('Pasta alterada durante o download.')
            if (target/'LEIA.txt').is_file(): shutil.copy2(target/'LEIA.txt',stage/'LEIA.txt')
            target.rename(backup)
        try: stage.rename(target)
        except BaseException:
            if backup.exists() and not target.exists(): backup.rename(target)
            raise
    return 'installed'

def download_model(path):
    from faster_whisper.utils import download_model as get_model
    get_model(REPO,output_dir=str(path),local_files_only=False)

def server_active():
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1',18900))==0

def main():
    p=argparse.ArgumentParser(); p.add_argument('--install',action='store_true'); p.add_argument('--preflight',action='store_true'); args=p.parse_args()
    if args.preflight:
        if server_active():
            print('Feche o servidor na porta 18900 antes de instalar.'); return 1
        return 0
    report={'mode':'ensaio offline','model_repo':REPO,'install':'not_requested','passed':False}
    try:
        if server_active(): raise RuntimeError('server_active')
        if args.install:
            if not model_files_ok(TARGET) and shutil.disk_usage(TARGET.parent).free<2*1024**3: raise RuntimeError('disk_space')
            report['install']=install_model(TARGET,download_model,lambda path: probe(path)['passed'])
        report.update(probe(TARGET))
    except Exception as exc:
        report['reason']=type(exc).__name__
        print('Falha:',str(exc) if isinstance(exc,ValueError) or str(exc) in ('server_active','disk_space') else type(exc).__name__)
    tmp=REPORT.with_suffix('.tmp'); tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,REPORT)
    print('Teste de voz:', 'APROVADO' if report['passed'] else 'NAO APROVADO', '|',report.get('reason'))
    return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
