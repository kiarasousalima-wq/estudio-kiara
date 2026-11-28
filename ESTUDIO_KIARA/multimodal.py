"""Private observation comparison. Different methods are not independent sources."""
import hashlib
import re

LIMIT=1000


def initialize(c):
    c.execute('''CREATE TABLE IF NOT EXISTS recognition_observations(
        event_id INTEGER NOT NULL REFERENCES events(id), method TEXT NOT NULL,
        position INTEGER NOT NULL, number TEXT NOT NULL, digest TEXT NOT NULL,
        at TEXT NOT NULL, PRIMARY KEY(event_id,method,position,number,digest))''')


def record(c,event,method,raw,candidates,at):
    digest=hashlib.sha256(raw).hexdigest()
    count=c.execute('SELECT count(*) FROM recognition_observations WHERE event_id=?',(event['id'],)).fetchone()[0]
    for item in candidates:
        position=item['position']; number=item['number']
        if not isinstance(position,int) or not 1<=position<=event['slots'] or not isinstance(number,str) or not re.fullmatch('[0-9]{'+str(event['digits'])+'}',number):
            continue
        if count>=LIMIT: break
        r=c.execute('INSERT OR IGNORE INTO recognition_observations VALUES(?,?,?,?,?,?)',(event['id'],method,position,number,digest,at))
        count+=r.rowcount
    return count>=LIMIT


def compare(c,eid):
    positions={}
    def candidate(pos,num):
        return positions.setdefault(pos,{}).setdefault(num,{'number':num,'methods':{},'sources':[]})
    rows=c.execute('''SELECT position,number,method,count(*) AS n FROM recognition_observations
                      WHERE event_id=? GROUP BY position,number,method''',(eid,))
    for r in rows:
        candidate(r['position'],r['number'])['methods'][r['method']]=r['n']
    rows=c.execute('''SELECT r.position,r.number,r.source,s.origin,s.role FROM receipts r JOIN sources s ON s.code=r.source
                      WHERE r.event_id=? AND r.id=(SELECT max(x.id) FROM receipts x WHERE x.event_id=r.event_id
                      AND x.source=r.source AND x.position=r.position) ORDER BY r.source''',(eid,))
    for r in rows:
        candidate(r['position'],r['number'])['sources'].append({'code':r['source'],'origin':r['origin'],'role':r['role']})
    current={r['position']:dict(r) for r in c.execute('SELECT position,number,status FROM entries WHERE event_id=?',(eid,))}
    out=[]
    for pos,values in sorted(positions.items()):
        candidates=[values[n] for n in sorted(values)]
        entry=current.get(pos)
        different=len(values)>1 or (entry is not None and entry['number'] not in values)
        methods=set(candidates[0]['methods'])
        if candidates[0]['sources']: methods.add('structured')
        state='divergencia' if different else 'coincidencia_metodos' if len(methods)>1 else 'leitura_isolada'
        out.append({'position':pos,'state':state,'candidates':candidates,'entry':entry,'requires_review':True})
    count=c.execute('SELECT count(*) FROM recognition_observations WHERE event_id=?',(eid,)).fetchone()[0]
    return {'event_id':eid,'positions':out,'observation_count':count,'limit':LIMIT,'limit_reached':count>=LIMIT,
            'note':'Coincidência entre métodos não comprova independência nem confirma resultados. Revisão obrigatória.'}
