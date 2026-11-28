"""Local, descriptive first-position history. Not a prediction or complete external feed."""
import csv, io, re
from datetime import date, datetime, time, timedelta, timezone
from pydantic import BaseModel, ConfigDict, Field
from fastapi import HTTPException

NAMES='Avestruz Águia Burro Borboleta Cachorro Cabra Carneiro Camelo Cobra Coelho Cavalo Elefante Galo Gato Jacaré Leão Macaco Porco Pavão Peru Touro Tigre Urso Veado Vaca'.split()
TZ=timezone(timedelta(hours=-3))
STALE_DAYS=7

class Import(BaseModel):
    model_config=ConfigDict(extra='forbid')
    csv:str=Field(min_length=1,max_length=512000)

def initialize(c):
    c.execute('''CREATE TABLE IF NOT EXISTS historical_first(label TEXT NOT NULL,date TEXT NOT NULL,time TEXT NOT NULL,number TEXT NOT NULL,source TEXT NOT NULL,imported TEXT NOT NULL,PRIMARY KEY(label,date,time))''')
    c.execute('CREATE INDEX IF NOT EXISTS historical_scope ON historical_first(label,time,date)')
    c.execute('CREATE INDEX IF NOT EXISTS event_history_scope ON events(label,time,date)')

def local(now): return now.astimezone(TZ)
def scope(label,clock):
    label=label.strip()
    if not label or len(label)>80 or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',clock): raise HTTPException(422,'Informe identificação e horário HH:MM válidos.')
    return label,clock

def import_csv(c,payload,now):
    reader=csv.DictReader(io.StringIO(payload.lstrip('\ufeff')),strict=True)
    if reader.fieldnames!=['label','date','time','number','source']:
        raise HTTPException(422,'Cabeçalho obrigatório: label,date,time,number,source')
    inserted=duplicate=0
    try:
        for i,row in enumerate(reader,2):
            if i>5001: raise ValueError('Limite de 5000 registros por importação.')
            if None in row or any(v is None for v in row.values()): raise ValueError(f'Linha {i}: colunas incorretas.')
            label,clock=scope(row['label'],row['time'].strip()); day=row['date'].strip(); num=row['number'].strip(); src=row['source'].strip()
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day): raise ValueError(f'Linha {i}: data inválida.')
            d=date.fromisoformat(day)
            if datetime.combine(d,time.fromisoformat(clock),TZ)>local(now): raise ValueError(f'Linha {i}: sessão futura.')
            if not re.fullmatch(r'[0-9]{4}',num) or not src or len(src)>200: raise ValueError(f'Linha {i}: quatro dígitos e origem obrigatórios.')
            old=c.execute('SELECT number FROM historical_first WHERE label=? AND date=? AND time=?',(label,day,clock)).fetchone()
            if old:
                if old['number']!=num: raise HTTPException(409,f'Linha {i}: divergência no arquivo histórico. Nenhum registro deste lote foi importado.')
                duplicate+=1;continue
            c.execute('INSERT INTO historical_first VALUES(?,?,?,?,?,?)',(label,day,clock,num,src,now.isoformat()));inserted+=1
    except (ValueError,csv.Error) as e: raise HTTPException(422,str(e)) from e
    if not inserted and not duplicate: raise HTTPException(422,'Arquivo sem registros.')
    return {'inserted':inserted,'duplicates':duplicate,'mode':'histórico informado localmente'}

def summary(c,label,clock,now,before=None,verification=None):
    label,clock=scope(label,clock); t=local(now); today=t.date().isoformat()
    cutoff=(before or (today if clock<=t.strftime('%H:%M') else (t.date()-timedelta(days=1)).isoformat()))
    # For a session preview, omit that session and all later sessions.
    op='<' if before else '<='
    imported=c.execute(f'SELECT date,number,source,imported AS updated FROM historical_first WHERE label=? AND time=? AND date {op} ?',(label,clock,cutoff))
    live=c.execute(f'''SELECT e.date,n.number,n.source,n.updated,e.id AS event_id FROM entries n JOIN events e ON e.id=n.event_id WHERE e.label=? AND e.time=? AND e.date {op} ? AND n.position=1 AND e.digits=4 AND n.status IN ('confirmado','corrigido')''',(label,clock,cutoff))
    rows={}; conflicts=set()
    for r in [*imported,*live]:
        r=dict(r); day=r['date']; num=r['number']
        if 'event_id' in r and verification and verification(c,r['event_id'],1)['state']=='conflict': conflicts.add(day)
        if day in rows:
            if rows[day]['number']!=num: conflicts.add(day)
            else:
                rows[day]['sources']=sorted(set(rows[day]['sources']+[r['source']]))
                rows[day]['updated']=max(rows[day]['updated'],r['updated'])
        else: rows[day]={'date':day,'number':num,'sources':[r['source']],'updated':r['updated'],'group':((int(num[-2:])-1)%100)//4+1}
    records=sorted((r for day,r in rows.items() if day not in conflicts),key=lambda r:r['date'],reverse=True)
    latest=records[0]['date'] if records else None
    status='conflict' if conflicts else 'empty' if not records else 'stale' if (t.date()-date.fromisoformat(latest)).days>STALE_DAYS else 'sample'
    ranking=[]
    if status=='sample':
        seen={}
        for ix,r in enumerate(records): seen.setdefault(r['group'],ix)
        ranking=[{'group':g,'animal':name,'draws_without':seen.get(g,len(records)),'lower_bound':g not in seen} for g,name in enumerate(NAMES,1)]
        ranking.sort(key=lambda x:(-x['draws_without'],x['group']));ranking=ranking[:5]
    return {'label':label,'time':clock,'status':status,'sample_size':len(records),'latest_date':latest,'oldest_date':records[-1]['date'] if records else None,'last_update':max((r['updated'] for r in records),default=None),'conflict_dates':sorted(conflicts),'top5':ranking,'history':records[:500],'history_limit':500,'coverage':'Amostra local; continuidade e origem externa não verificadas. Contagem de registros disponíveis, não de sorteios faltantes.','stale_days':STALE_DAYS}

def public_cards(c,view,now,verification):
    cards=[]
    for p in view['panels']:
        e=p['event']
        if e['digits']!=4:continue
        s=summary(c,e['label'],e['time'],now,before=e['date'],verification=verification)
        cards.append({k:v for k,v in s.items() if k not in ('history','conflict_dates')})
    return {'rotation_seconds':60,'cards':cards,'active_index':int(now.timestamp()//60)%len(cards) if cards else None}
