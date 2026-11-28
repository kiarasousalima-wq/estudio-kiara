"""Administrative observation of local inputs and the official Federal connector."""
from datetime import datetime, timedelta
import federal_source


def initialize(c):
    columns={r['name'] for r in c.execute('PRAGMA table_info(sources)')}
    if 'enabled' not in columns:
        c.execute('ALTER TABLE sources ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1')
    c.execute('''CREATE TABLE IF NOT EXISTS federal_health(id INTEGER PRIMARY KEY CHECK(id=1),duration_ms INTEGER,failures INTEGER NOT NULL DEFAULT 0)''')
    c.execute('INSERT OR IGNORE INTO federal_health(id) VALUES(1)')


def federal_attempt(c, duration_ms, ok):
    c.execute('UPDATE federal_health SET duration_ms=?,failures=CASE WHEN ? THEN 0 ELSE failures+1 END WHERE id=1',(duration_ms,int(ok)))


def snapshot(c, now, busy):
    rows=[dict(r) for r in c.execute('''SELECT s.code,s.name,s.origin,s.role,s.enabled,COUNT(r.id) AS count,MAX(r.at) AS last_receipt
        FROM sources s LEFT JOIN receipts r ON r.source=s.code GROUP BY s.code ORDER BY s.code''')]
    origins={}
    for r in rows:
        if r['origin']: origins[r['origin']]=origins.get(r['origin'],0)+1
    for r in rows:
        r['enabled']=bool(r['enabled']); r['shared_origin']=bool(r['origin'] and origins[r['origin']]>1)
        r['state']=('paused' if not r['enabled'] else 'no_receipts' if not r['last_receipt'] else
                    'old_receipt' if now-datetime.fromisoformat(r['last_receipt'])>timedelta(hours=1) else 'recent')
    f=federal_source.read(c,now); m=federal_source.monitor_state(c,now)
    duration,failures=c.execute('SELECT duration_ms,failures FROM federal_health WHERE id=1').fetchone()
    return {'sources':rows,'federal':{'state':f['status'],'last_valid':f['checked'],'last_attempt':f['attempted'],'error':f['error'],
        'stale':f['stale'],'duration_ms':duration,'failures':failures,'monitor_enabled':m['enabled'],'next_check':m['next_check'],'busy':busy},
        'notice':'Recebimentos locais não comprovam disponibilidade externa; ausência recente não significa falha. Origens são declaradas pelo operador.'}
