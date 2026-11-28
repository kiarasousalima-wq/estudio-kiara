"""Local audio library. No audio leaves this machine."""
import json, os, shutil, subprocess, tempfile
from pathlib import Path
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict

Track=Literal['cover','custom','custom2','custom3']
TRACKS={'cover':'Avisa no grupo que a Kiara chegou (Cover)','custom':'Música importada 1','custom2':'Música importada 2','custom3':'Música importada 3'}
LIMIT=20*1024*1024
class Settings(BaseModel):
    model_config=ConfigDict(extra='forbid')
    enabled:bool=False
    rights_confirmed:bool=False
    track:Track='cover'
    master_volume:int=Field(default=75,ge=0,le=100)
    music_volume:int=Field(default=25,ge=0,le=100)
    effects_volume:int=Field(default=45,ge=0,le=100)
    effects:bool=True
    ducking:bool=True
    muted:bool=False

def initialize(c):
    c.execute('CREATE TABLE IF NOT EXISTS audio_settings(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL)')
    c.execute('INSERT OR IGNORE INTO audio_settings VALUES(1,?)',(Settings().model_dump_json(),))
def read(c): return Settings.model_validate_json(c.execute('SELECT payload FROM audio_settings WHERE id=1').fetchone()[0])
def write(c,s):
    c.execute('UPDATE audio_settings SET payload=? WHERE id=1',(s.model_dump_json(),));return s

def target(root,bundled,track):
    if track not in TRACKS:raise HTTPException(404,'Música inexistente.')
    return bundled/'kiara-cover.mp3' if track=='cover' else root/(track+'.mp3')

def catalog(root,bundled):
    result=[]
    for k,title in TRACKS.items():
        p=target(root,bundled,k)
        result.append({'id':k,'title':title,'available':p.is_file(),'url':f'/media/audio/{k}?v={p.stat().st_mtime_ns}' if p.is_file() else None})
    return result

def public(c,root,bundled):
    s=read(c); row=next(r for r in catalog(root,bundled) if r['id']==s.track)
    return {**s.model_dump(),'url':row['url'],'enabled':s.enabled and s.rights_confirmed and row['available']}

def save(root,bundled,track,raw):
    if track=='cover':raise HTTPException(422,'A música fornecida é preservada; escolha um espaço de importação.')
    p=target(root,bundled,track)
    if not raw or len(raw)>LIMIT:raise HTTPException(422,'Arquivo vazio ou acima de 20 MiB.')
    probe=shutil.which('ffprobe')
    if not probe:raise HTTPException(503,'Instale FFmpeg/FFprobe para validar novos MP3.')
    with tempfile.NamedTemporaryFile(dir=root,suffix='.mp3',delete=False) as f:
        tmp=Path(f.name);f.write(raw)
    try:
        r=subprocess.run([probe,'-v','error','-show_streams','-show_format','-of','json',str(tmp)],capture_output=True,check=True,timeout=15)
        d=json.loads(r.stdout); aud=[s for s in d['streams'] if s['codec_type']=='audio']
        if len(aud)!=1 or aud[0]['codec_name']!='mp3' or not 0.2<=float(d['format']['duration'])<=3600:raise ValueError('Use MP3 válido de até 60 minutos.')
        os.replace(tmp,p)
    except (subprocess.SubprocessError,ValueError,KeyError,OSError,TypeError) as e:raise HTTPException(422,'MP3 inválido ou incompatível.') from e
    finally:tmp.unlink(missing_ok=True)
