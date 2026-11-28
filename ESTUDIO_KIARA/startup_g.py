"""Readiness and minimal startup status. Does not save HTTP bodies or credentials."""
import http.client
import json
import os
from pathlib import Path
import platform
import socket
import time
from datetime import datetime, timezone
import uuid

STATUS='STATUS_INICIALIZACAO_G.json'
STAGES={'python','integridade','ambiente_virtual','dependencias','pip_check','importacoes','porta','servidor','pronto','encerrado'}
STATES={'em_andamento','falha','ok','encerrado'}
REASONS={'','RuntimeError','ValueError','OSError','CalledProcessError','FileNotFoundError','PermissionError','TimeoutError','KeyboardInterrupt','servidor_encerrado','tempo_limite','porta_ocupada','python_nao_validado','ambiente_incompativel','ModuleNotFoundError','Exception'}

def record(root, stage, state, reason='', exit_code=None):
    root=Path(root)
    data={'stage':stage if stage in STAGES else 'servidor','state':state if state in STATES else 'falha','reason':reason if reason in REASONS else 'Exception','exit_code':exit_code if type(exit_code) is int else None,'python':platform.python_version(),'at':datetime.now(timezone.utc).isoformat()}
    tmp=root/(STATUS+'.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(data),encoding='utf-8');tmp.replace(root/STATUS)
    finally:tmp.unlink(missing_ok=True)
    return data

def read_status(root):
    try:
        d=json.loads((Path(root)/STATUS).read_text(encoding='utf-8'))
        if d['stage'] not in STAGES or d['state'] not in STATES:raise ValueError()
        return {'stage':d['stage'],'state':d['state'],'reason':d['reason'] if d['reason'] in REASONS else 'Exception','exit_code':d['exit_code'] if type(d['exit_code']) is int else None,'python':d['python'] if isinstance(d['python'],str) and all(c.isdigit() or c=='.' for c in d['python']) else '?','at':datetime.fromisoformat(d['at']).isoformat()}
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return {'state':'ausente'}

def port_available(port=18900):
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
            if os.name=='nt':s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else:s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind(('127.0.0.1',port))
        return True
    except OSError:return False

def ready(token,port=18900):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
    try:
        c.request('GET','/api/startup')
        r=c.getresponse(); body=r.read(4096)
        return r.status==200 and json.loads(body)=={'startup':token,'ready':True}
    except (OSError,ValueError,http.client.HTTPException):return False
    finally:c.close()

def wait_ready(child,probe,timeout=45):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        code=child.poll()
        if code is not None:return 'servidor_encerrado',code
        if probe() and child.poll() is None:return 'pronto',None
        time.sleep(.1)
    return 'tempo_limite',None
