"""Explicit operator announcements, kept separate from source verification."""
from datetime import datetime, timedelta
import re
import scheduling

def initialize(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS announcement_settings(id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL DEFAULT 0);
    INSERT OR IGNORE INTO announcement_settings VALUES(1,0);
    CREATE TABLE IF NOT EXISTS announcements(event_id INTEGER NOT NULL REFERENCES events(id),position INTEGER NOT NULL,number TEXT NOT NULL,source TEXT NOT NULL,updated TEXT NOT NULL,PRIMARY KEY(event_id,position));''')

def enabled(c):
    return bool(c.execute('SELECT enabled FROM announcement_settings WHERE id=1').fetchone()[0])

def list_for_event(c,eid):
    return [dict(r) for r in c.execute('SELECT * FROM announcements WHERE event_id=? ORDER BY position',(eid,))]

def validate(event,position,number,source,now):
    if scheduling.reference_market(event['label']) is None or event['digits']!=4 or event['slots']<5:
        raise ValueError('Anúncio provisório disponível somente para Rio ou Look com 4 dígitos.')
    if not (1<=position<=event['slots']) or not re.fullmatch(r'[0-9]{4}',number):
        raise ValueError('Informe posição e número de quatro dígitos válidos.')
    if not source.strip(): raise ValueError('Informe a origem acompanhada pelo operador.')
    scheduled=datetime.fromisoformat(event['date']+'T'+event['time']).replace(tzinfo=scheduling.LOCAL)
    if not scheduled-timedelta(minutes=10)<=now<=scheduled+timedelta(minutes=90):
        raise ValueError('Fora da janela de anúncio: 10 minutos antes até 90 depois da sessão.')

def record(c,event,position,number,source,now):
    validate(event,position,number,source,now)
    old=c.execute('SELECT * FROM announcements WHERE event_id=? AND position=?',(event['id'],position)).fetchone()
    at=now.isoformat(timespec='milliseconds')
    if old and old['number']==number and old['source']==source.strip(): return dict(old)
    c.execute('INSERT INTO announcements VALUES(?,?,?,?,?) ON CONFLICT(event_id,position) DO UPDATE SET number=excluded.number,source=excluded.source,updated=excluded.updated',
              (event['id'],position,number,source.strip(),at))
    c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',
              (event['id'],position,'announce_correct' if old else 'announce',old['number'] if old else None,number,source.strip(),at))
    return {'event_id':event['id'],'position':position,'number':number,'source':source.strip(),'updated':at}

def retract(c,event,position,now):
    old=c.execute('SELECT * FROM announcements WHERE event_id=? AND position=?',(event['id'],position)).fetchone()
    if old is None: return {'retracted':False}
    c.execute('DELETE FROM announcements WHERE event_id=? AND position=?',(event['id'],position))
    c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',
              (event['id'],position,'announce_retract',old['number'],None,old['source'],now.isoformat(timespec='milliseconds')))
    return {'retracted':True}

def overlay(c,panel,rows,now):
    if not enabled(c): return rows
    event=panel['event']
    scheduled=datetime.fromisoformat(event['date']+'T'+event['time']).replace(tzinfo=scheduling.LOCAL)
    if not scheduled-timedelta(minutes=10)<=now<=scheduled+timedelta(minutes=90): return rows
    by_pos={r['position']:r for r in rows}
    for a in list_for_event(c,event['id']):
        r=by_pos.get(a['position'])
        if r and r['verification']=='conflict': continue
        if r and r['number'] is not None:
            if r['number']!=a['number']: r['correction_before']=a['number']
        else:
            by_pos[a['position']]={'position':a['position'],'number':a['number'],
                                   'status':'anunciado','verification':'operator_announcement',
                                   'source':a['source']}
    return sorted(by_pos.values(),key=lambda r:r['position'])
