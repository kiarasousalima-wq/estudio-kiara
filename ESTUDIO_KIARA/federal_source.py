"""Read-only official Federal result connector. No automatic publication."""
import json
import re
from datetime import datetime, timedelta, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError

URL='https://servicebus2.caixa.gov.br/portaldeloterias/api/federal'
MAX_BYTES=256*1024
class SourceError(ValueError): pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def fetch():
    request=Request(URL,headers={'Accept':'application/json','User-Agent':'Kiara-Consulta/1.0'})
    try:
        with build_opener(NoRedirect()).open(request,timeout=8) as r:
            if r.headers.get_content_type()!='application/json': raise SourceError('Resposta não é JSON.')
            raw=r.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES: raise SourceError('Resposta acima do limite.')
        return json.loads(raw)
    except (URLError,OSError,UnicodeError,json.JSONDecodeError) as e:
        raise SourceError('Não foi possível consultar a CAIXA. Verifique a rede e tente novamente.') from e

def parse(data,now):
    if not isinstance(data,dict) or data.get('tipoJogo')!='LOTERIA_FEDERAL': raise SourceError('Modalidade inesperada.')
    contest=data.get('numero')
    if type(contest) is not int or not 1<=contest<=999999: raise SourceError('Concurso inválido.')
    try:
        day=datetime.strptime(data.get('dataApuracao',''),'%d/%m/%Y').date()
    except (TypeError,ValueError) as e: raise SourceError('Data inválida.') from e
    if day>now.astimezone(timezone(timedelta(hours=-3))).date(): raise SourceError('Data futura não aceita.')
    numbers=data.get('listaDezenas')
    if not isinstance(numbers,list) or len(numbers)!=5 or any(not isinstance(x,str) or not re.fullmatch(r'[0-9]{5,6}',x) for x in numbers): raise SourceError('Lista de cinco bilhetes inválida.')
    return {'contest':contest,'date':day.isoformat(),'numbers':numbers,'source':'CAIXA · Loteria Federal'}

def initialize(c):
    c.execute('CREATE TABLE IF NOT EXISTS federal_cache(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT, checked TEXT, attempted TEXT, error TEXT)')
    c.execute('INSERT OR IGNORE INTO federal_cache(id) VALUES(1)')

def read(c,now):
    raw,checked,attempted,error=c.execute('SELECT payload,checked,attempted,error FROM federal_cache WHERE id=1').fetchone()
    return {'result':json.loads(raw) if raw else None,'checked':checked,'attempted':attempted,'error':error,'status':'error' if error else 'ok' if raw else 'not_checked','stale':not checked or bool(error) or now-datetime.fromisoformat(checked)>timedelta(minutes=15)}

def record(c,result,now):
    old=read(c,now)['result']
    if old and (result['contest']<old['contest'] or result['date']<old['date']): raise SourceError('Concurso anterior; cache preservado.')
    if old and result['contest']==old['contest'] and result!=old: raise SourceError('Divergência no mesmo concurso; revisar no portal oficial.')
    at=now.isoformat(); c.execute('UPDATE federal_cache SET payload=?,checked=?,attempted=?,error=NULL WHERE id=1',(json.dumps(result,ensure_ascii=False),at,at))

def fail(c,error,now):
    c.execute('UPDATE federal_cache SET attempted=?,error=? WHERE id=1',(now.isoformat(),str(error)[:200]))

# Separate administrative archive; no writes to local sessions or public output.
def initialize_archive(c):
    c.execute('''CREATE TABLE IF NOT EXISTS federal_archive(contest INTEGER PRIMARY KEY,payload TEXT NOT NULL,first_seen TEXT NOT NULL,last_seen TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS federal_schedule(id INTEGER PRIMARY KEY CHECK(id=1),next_date TEXT,next_contest INTEGER)''')
    c.execute('INSERT OR IGNORE INTO federal_schedule(id) VALUES(1)')
    # Upgrade existing installations without re-fetching the old cache.
    raw,checked=c.execute('SELECT payload,checked FROM federal_cache WHERE id=1').fetchone()
    if raw and checked:
        old=json.loads(raw)
        c.execute('INSERT OR IGNORE INTO federal_archive VALUES(?,?,?,?)',(old['contest'],raw,checked,checked))

def archive(c,result,raw,now):
    payload=json.dumps(result,ensure_ascii=False,sort_keys=True)
    previous=c.execute('SELECT payload FROM federal_archive WHERE contest=?',(result['contest'],)).fetchone()
    if previous and json.loads(previous[0])!=result:
        raise SourceError('Divergência no arquivo histórico; registro anterior preservado.')
    at=now.isoformat()
    c.execute('INSERT INTO federal_archive VALUES(?,?,?,?) ON CONFLICT(contest) DO UPDATE SET last_seen=excluded.last_seen',(result['contest'],payload,at,at))
    next_date=None; next_contest=None
    try:
        d=datetime.strptime(raw.get('dataProximoConcurso',''),'%d/%m/%Y').date()
        n=raw.get('numeroConcursoProximo')
        if type(n) is int and n>result['contest'] and d.isoformat()>result['date'] and d>=now.astimezone(timezone(timedelta(hours=-3))).date():
            next_date=d.isoformat();next_contest=n
    except (TypeError,ValueError): pass
    c.execute('UPDATE federal_schedule SET next_date=?,next_contest=? WHERE id=1',(next_date,next_contest))

def history(c,now):
    status=read(c,now)
    day,contest=c.execute('SELECT next_date,next_contest FROM federal_schedule WHERE id=1').fetchone()
    if status['stale'] or (day and day<now.astimezone(timezone(timedelta(hours=-3))).date().isoformat()): day=contest=None
    records=[dict(json.loads(r[0]),first_seen=r[1],last_seen=r[2]) for r in c.execute('SELECT payload,first_seen,last_seen FROM federal_archive ORDER BY contest DESC LIMIT 100')]
    return {'records':records,'total':c.execute('SELECT count(*) FROM federal_archive').fetchone()[0], 'schedule':{'date':day,'contest':contest,'time':None,'state':'date_only' if day else 'unknown'},'coverage':'Apenas concursos recebidos pelo programa; histórico incompleto. Nenhum horário inferido.'}

def compare(c,eid,contest):
    event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
    row=c.execute('SELECT payload,last_seen FROM federal_archive WHERE contest=?',(contest,)).fetchone()
    if not event or not row: return None
    result=json.loads(row[0]); numbers=result['numbers']
    if event['label'].strip().casefold() not in ('federal','loteria federal') or event['date']!=result['date'] or event['slots']!=5 or any(len(n)!=event['digits'] for n in numbers):
        raise SourceError('Sessão incompatível: confira modalidade, data, cinco posições e quantidade de dígitos. Não há confirmação automática do horário.')
    local={r['position']:dict(r) for r in c.execute('SELECT position,number,status FROM entries WHERE event_id=?',(eid,))}
    positions=[]
    for i,n in enumerate(numbers,1):
        r=local.get(i)
        positions.append({'position':i,'external':n,'local':r['number'] if r else None,'local_status':r['status'] if r else None,'state':'missing' if not r else 'match' if r['number']==n else 'different'})
    return {'event_id':eid,'contest':contest,'date':result['date'],'source':result['source'],'last_seen':row[1],'positions':positions,'read_only':True,'notice':'Comparação de arquivo; confirme a correspondência e ordem no portal oficial. Sem alteração local.'}


def initialize_monitor(c):
    c.execute('CREATE TABLE IF NOT EXISTS federal_monitor(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), interval_seconds INTEGER NOT NULL CHECK(interval_seconds BETWEEN 300 AND 3600))')
    c.execute('INSERT OR IGNORE INTO federal_monitor VALUES(1,0,300)')

def monitor_state(c,now):
    enabled,interval=c.execute('SELECT enabled,interval_seconds FROM federal_monitor WHERE id=1').fetchone()
    status=read(c,now)
    # A failed attempt must not trigger repeated requests in a tight loop.
    delay=max(interval,900) if status['error'] else interval
    due_at=datetime.fromisoformat(status['attempted'])+timedelta(seconds=delay) if status['attempted'] else now
    return {'enabled':bool(enabled),'interval_seconds':interval,'next_check':due_at.isoformat() if enabled else None,'due':bool(enabled and now>=due_at),'error_backoff_seconds':900,'read_only':True}
