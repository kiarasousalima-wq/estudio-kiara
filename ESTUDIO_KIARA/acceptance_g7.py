"""Read-only local acceptance sampling. Only allowlisted aggregates leave memory."""
import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import http.client
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import shutil
import time
import acceptance_f
import bootstrap
from voice_setup import model_files_ok

ROOT = Path(__file__).resolve().parent

class KeyParser(HTMLParser):
    key = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and a.get('name') == 'kiara-key':
            self.key = a.get('content')

def extract_key(body):
    parser = KeyParser(); parser.feed(body.decode('utf-8','replace'))
    return parser.key

def get_json(path, key):
    conn = http.client.HTTPConnection('127.0.0.1',18900,timeout=5)
    try:
        conn.request('GET',path,headers={'X-Kiara-Key':key})
        r=conn.getresponse(); body=r.read(2_000_001)
        if r.status!=200 or len(body)>2_000_000:return {}
        obj=json.loads(body)
        return obj if isinstance(obj,dict) else {}
    except (OSError,ValueError,http.client.HTTPException):return {}
    finally:conn.close()

def sample():
    rows=acceptance_f.probe_http()
    d={'http_ok':sum(r['ok'] for r in rows),'http_total':len(rows),'http_max_ms':max(r['ms'] for r in rows)}
    try:
        status,body=acceptance_f.request(18900,'/controle')
        key=extract_key(body) if status==200 else None
    except (OSError,ValueError,http.client.HTTPException):key=None
    if key:
        obs=get_json('/api/obs',key)
        d['obs']={k:obs.get(k) for k in ('connected','ready','streaming','base_width','base_height')}
        d['obs']['scene_active']=obs.get('current_scene')=='Kiara - Ensaio local'
        if obs.get('streaming') is True:return d
        health=get_json('/api/stability',key)
        d.update(process=health.get('process',{}),workers=health.get('workers',{}),backup_error=bool(health.get('backup_error')))
    return d

def numeric(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>=0

def summarize(rows,elapsed,complete):
    counts={'healthy':0,'error':0,'delayed':0,'stopped':0,'starting':0,'unknown':0}
    restarts=0; prev=None; rss=[]; cpu=[]; http_ms=[]
    for row in rows:
        p=row.get('process',{}); up=p.get('uptime_seconds')
        if numeric(up):
            if prev is not None and up<prev:restarts+=1
            prev=up
        if numeric(p.get('rss_mib')):rss.append(p['rss_mib'])
        if numeric(p.get('cpu_one_core_pct')):cpu.append(p['cpu_one_core_pct'])
        if numeric(row.get('http_max_ms')):http_ms.append(row['http_max_ms'])
        for name in ('local','federal'):
            state=row.get('workers',{}).get(name,{}).get('state')
            counts[state if state in counts else 'unknown']+=1
    def obs_count(k):return sum(r.get('obs',{}).get(k) is True for r in rows)
    streaming=bool(obs_count('streaming'))
    return {'samples':len(rows),'elapsed_seconds':round(elapsed,1),'complete':bool(complete and not streaming),
        'http_ok':sum(r['http_ok'] for r in rows),'http_total':sum(r['http_total'] for r in rows),
        'http_max_ms':max(http_ms,default=None),'obs_connected_samples':obs_count('connected'),'obs_ready_samples':obs_count('ready'),
        'obs_scene_active_samples':obs_count('scene_active'),'obs_fullhd_samples':sum(r.get('obs',{}).get('base_width')==1920 and r.get('obs',{}).get('base_height')==1080 for r in rows),
        'streaming_detected':streaming,'restarts_observed':restarts,'worker_states':counts,
        'backup_error_samples':sum(r.get('backup_error') is True for r in rows),'rss_max_mib':max(rss,default=None),'cpu_max_one_core_pct':max(cpu,default=None)}

def run(seconds,interval,probe=sample,clock=time.monotonic,sleep=time.sleep,progress=None):
    started=clock(); rows=[]; complete=False
    try:
        while True:
            row=probe(); rows.append(row)
            elapsed=clock()-started
            if progress:progress(len(rows),round(elapsed),row['http_ok'],row['http_total'])
            if row.get('obs',{}).get('streaming') is True:break
            if elapsed>=seconds:complete=True;break
            sleep(min(interval,max(0,seconds-elapsed)))
    except KeyboardInterrupt:pass
    return summarize(rows,clock()-started,complete)

def prerequisites(root):
    try:integrity=not bootstrap.check_files(root)
    except (OSError,ValueError):integrity=False
    try:voice=importlib.metadata.version('faster-whisper')
    except importlib.metadata.PackageNotFoundError:voice=None
    return {'manifest_ok':integrity,'system':platform.system(),'python':platform.python_version(),
        'voice_package_present':voice is not None,'voice_model_files_present':model_files_ok(root/'modelos'/'whisper'),
        'ffmpeg_on_path':bool(shutil.which('ffmpeg')),'ffprobe_on_path':bool(shutil.which('ffprobe')),
        'tesseract_on_path':bool(shutil.which('tesseract'))}

def main():
    p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=1800);p.add_argument('--interval',type=int,default=15);a=p.parse_args()
    if not 1<=a.seconds<=14400 or not 1<=a.interval<=60:p.error('Parâmetros fora dos limites')
    print('Teste local somente de leitura. Mantenha OBS fora de transmissão. Ctrl+C salva amostra parcial.',flush=True)
    pre=prerequisites(ROOT)
    r=run(a.seconds,a.interval,progress=lambda n,t,ok,total:print(f'Amostra {n}: {t}s | HTTP {ok}/{total}',flush=True))
    data={'date_utc':datetime.now(timezone.utc).isoformat(),'target_seconds':a.seconds,'prerequisites':pre,'measurements':r,
        'scope':'Somente HTTP local, indicadores do servidor e estado reportado pela ponte OBS. Não mede renderização, áudio, fontes externas, acurácia ou qualidade visual. Nenhuma aprovação automática.'}
    out=ROOT/'RELATORIO_ACEITACAO_G7.json';out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Relatório salvo: RELATORIO_ACEITACAO_G7.json',flush=True)
    return 0 if r['complete'] and pre['manifest_ok'] and r['http_total']>0 and r['http_ok']==r['http_total'] else 1

if __name__=='__main__':raise SystemExit(main())
