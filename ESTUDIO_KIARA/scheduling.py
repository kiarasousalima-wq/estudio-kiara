"""Local recurring calendar and independent display windows (UTC-03:00)."""
import json
from datetime import datetime, timedelta, timezone
from math import ceil
from pydantic import BaseModel, Field, ConfigDict, field_validator
from datetime import date
from typing import Literal

LOCAL=timezone(timedelta(hours=-3))
class Rule(BaseModel):
    model_config=ConfigDict(extra='forbid')
    label:str=Field(min_length=1,max_length=80)
    time:str=Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    weekdays:list[int]=Field(min_length=1,max_length=7)
    exceptions:list[date]=Field(default_factory=list,max_length=366)
    slots:int=Field(ge=1,le=20)
    digits:int=Field(ge=1,le=8)
    max_wait_minutes:int=Field(default=180,ge=30,le=720)
    @field_validator('weekdays')
    @classmethod
    def valid_days(cls,v):
        if any(x not in range(7) for x in v) or len(set(v))!=len(v): raise ValueError('Dias inválidos ou repetidos.')
        return sorted(v)
    @field_validator('label')
    @classmethod
    def clean_label(cls,v):
        if not v.strip(): raise ValueError('Informe a identificação.')
        return v.strip()
class FederalDate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    date:date
    time:str=Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    digits:Literal[5,6]
    confirmed:Literal[True]

class Mode(BaseModel):
    model_config=ConfigDict(extra='forbid')
    mode:Literal['manual','auto']
class Enabled(BaseModel):
    model_config=ConfigDict(extra='forbid')
    enabled:bool

def initialize(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS schedule_rules(id INTEGER PRIMARY KEY,label TEXT NOT NULL,time TEXT NOT NULL,weekdays TEXT NOT NULL,exceptions TEXT NOT NULL,slots INTEGER NOT NULL,digits INTEGER NOT NULL,max_wait_minutes INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS schedule_events(rule_id INTEGER NOT NULL REFERENCES schedule_rules(id),date TEXT NOT NULL,event_id INTEGER NOT NULL UNIQUE REFERENCES events(id),PRIMARY KEY(rule_id,date));
    CREATE TABLE IF NOT EXISTS schedule_mode(id INTEGER PRIMARY KEY CHECK(id=1),mode TEXT NOT NULL);
    INSERT OR IGNORE INTO schedule_mode VALUES(1,'manual');''')
    columns={r[1] for r in c.execute('PRAGMA table_info(schedule_rules)')}
    if 'exact_date' not in columns: c.execute('ALTER TABLE schedule_rules ADD COLUMN exact_date TEXT')
    if 'source' not in columns: c.execute('ALTER TABLE schedule_rules ADD COLUMN source TEXT')

def rules(c):
    return [{**dict(r),'weekdays':json.loads(r['weekdays']),'exceptions':json.loads(r['exceptions']),'enabled':bool(r['enabled'])} for r in c.execute('SELECT * FROM schedule_rules ORDER BY time,label,id')]

def overlap(a,b):
    def name(r):
        n=r['label'].strip().casefold()
        return 'federal' if n in ('federal','loteria federal') else r['label']
    if name(a)!=name(b): return False
    da,db=a.get('exact_date'),b.get('exact_date')
    # Federal has one scheduled session per date in this local calendar.
    if da and db: return da==db and (name(a)=='federal' or a['time']==b['time'])
    if da or db:
        d,rec=(da,b) if da else (db,a)
        return (name(a)=='federal' or a['time']==b['time']) and date.fromisoformat(d).weekday() in rec['weekdays'] and d not in rec['exceptions']
    return a['time']==b['time'] and bool(set(a['weekdays']) & set(b['weekdays']))

REFERENCE_TIMES={
    'Rio':['09:20','11:20','14:20','16:20','18:20','21:20'],
    'Look':['07:20','09:20','11:20','14:20','16:20','18:20','21:20','23:20'],
}

def reference_market(label):
    name=label.strip().casefold()
    if name.startswith(('rio','pt rio','pt-rio')): return 'Rio'
    if name.startswith('look'): return 'Look'
    return None

def import_reference(c,now):
    """Add missing reference slots without overwriting existing operator rules."""
    inserted=skipped=0
    existing=rules(c)
    for market,times in REFERENCE_TIMES.items():
        for hhmm in times:
            days=[0,1,2,3,4,6] if market=='Rio' and hhmm=='18:20' else list(range(7))
            collision=any(r['enabled'] and not r['exact_date'] and
                          reference_market(r['label'])==market and r['time']==hhmm and
                          bool(set(r['weekdays']) & set(days)) for r in existing)
            if collision:
                skipped+=1;continue
            label=f'{market} {hhmm.replace(":","h")}'
            rid=c.execute('INSERT INTO schedule_rules(label,time,weekdays,exceptions,slots,digits,max_wait_minutes,source) VALUES(?,?,?,?,?,?,?,?)',
                          (label,hhmm,json.dumps(days),'[]',7,4,90,'Grade de referência · conferir com a loteria')).lastrowid
            existing.append({'id':rid,'label':label,'time':hhmm,'weekdays':days,'exceptions':[],'exact_date':None,'enabled':True})
            inserted+=1
    set_mode(c,'auto')
    generate(c,now)
    return {'inserted':inserted,'skipped':skipped,'mode':'auto','total_reference':14}

def generate(c,now):
    today=now.astimezone(LOCAL).date()
    for r in rules(c):
        if not r['enabled']: continue
        # Tomorrow is generated even before midnight, including its early opening.
        for offset in range(8):
            day=today+timedelta(days=offset); ds=day.isoformat()
            if r['exact_date'] and ds!=r['exact_date']: continue
            if day.weekday() not in r['weekdays'] or ds in r['exceptions']: continue
            if c.execute('SELECT 1 FROM schedule_events WHERE rule_id=? AND date=?',(r['id'],ds)).fetchone(): continue
            # Reuse exactly matching previous manual session only if not already bound.
            existing=c.execute('''SELECT e.id FROM events e LEFT JOIN schedule_events s ON s.event_id=e.id WHERE s.event_id IS NULL AND e.label=? AND e.date=? AND e.time=? AND e.slots=? AND e.digits=? ORDER BY e.id LIMIT 1''',(r['label'],ds,r['time'],r['slots'],r['digits'])).fetchone()
            eid=existing['id'] if existing else c.execute('INSERT INTO events(label,date,time,slots,digits) VALUES(?,?,?,?,?)',(r['label'],ds,r['time'],r['slots'],r['digits'])).lastrowid
            c.execute('INSERT INTO schedule_events VALUES(?,?,?)',(r['id'],ds,eid))

def mode(c): return c.execute('SELECT mode FROM schedule_mode WHERE id=1').fetchone()[0]
def set_mode(c,value): c.execute('UPDATE schedule_mode SET mode=? WHERE id=1',(value,))
def entries(c,event,verify):
    return [{**dict(r),'verification':verify(c,event['id'],r['position'])['state']} for r in c.execute('SELECT position,number,status,source,updated FROM entries WHERE event_id=? ORDER BY position',(event['id'],))]

def view(c,now,verify):
    panels=[];next_event=None;expired=[]; local=now.astimezone(LOCAL); today=local.date()
    current_mode=mode(c)
    for e in c.execute('''SELECT e.*,r.max_wait_minutes FROM events e JOIN schedule_events s ON s.event_id=e.id JOIN schedule_rules r ON r.id=s.rule_id WHERE r.enabled=1 AND e.date>=? ORDER BY e.date,e.time,e.id''',((today-timedelta(days=1)).isoformat(),)):
        event=dict(e);limit=event.pop('max_wait_minutes');scheduled=datetime.fromisoformat(event['date']+'T'+event['time']).replace(tzinfo=LOCAL)
        seconds=ceil((scheduled-now).total_seconds())
        if seconds>0 and next_event is None: next_event={'event':event,'seconds':seconds}
        if seconds>600: continue
        rows=entries(c,event,verify)
        complete=len(rows)==event['slots'] and all(r['status'] in ('confirmado','corrigido') and r['verification']!='conflict' for r in rows)
        if complete:
            confirmed=max(datetime.fromisoformat(r['updated']) for r in rows)
            until=max(confirmed,scheduled)+timedelta(minutes=20)
            if now>=until: continue
            phase='confirmed' if seconds<=0 else 'countdown'
            remaining=ceil((until-now).total_seconds())
        else:
            until=scheduled+timedelta(minutes=limit)
            if now>=until:
                expired.append(event);continue
            phase='countdown' if seconds>0 else 'awaiting';remaining=max(0,seconds)
        panels.append({'event':event,'entries':rows,'phase':phase,'seconds':remaining,'scheduled_seconds':max(0,seconds)})
    if current_mode=='manual':
        selected=c.execute('SELECT e.* FROM events e JOIN state s ON s.event_id=e.id WHERE s.id=1').fetchone()
        panels=[{'event':dict(selected),'entries':entries(c,selected,verify),'phase':'manual','seconds':0,'scheduled_seconds':0}] if selected else []
    return {'automation':current_mode,'scene':'results' if panels else 'waiting','panels':panels,'next_event':next_event,'expired':expired,'event':panels[0]['event'] if panels else None,'entries':panels[0]['entries'] if panels else [],'mode':'ensaio','server_time':now.isoformat(timespec='milliseconds')}
