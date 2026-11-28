"""Local PDF prediction import and conservative comparison with checked prizes."""
from io import BytesIO
import re


KINDS = {'milhar': 4, 'centena': 3, 'dezena': 2, 'dupla': 2, 'terno': 3}
COMBO = re.compile(r'(?<!\d)(\d{2})\s*[-/xX]\s*(\d{2})(?:\s*[-/xX]\s*(\d{2}))?(?!\d)')
HEADING = re.compile(r'\b(milhares?|centenas?|dezenas?|duplas?|ternos?)\b', re.I)


def parse_text(text: str) -> list[dict]:
    found, seen, current = [], set(), None
    for line in text.splitlines():
        if re.match(r'^\s*(data|hora|horário|extr[aã]ção|sorteio|concurso)\s*:', line, re.I):
            continue
        hit = HEADING.search(line)
        if hit:
            current = hit.group(1).lower().rstrip('s')
            if current == 'milhare': current = 'milhar'
        if not line.strip():
            current = None
            continue
        matches = list(COMBO.finditer(line))
        groups = [[x for x in match.groups() if x is not None] for match in matches]
        if not groups and current in ('dupla', 'terno'):
            content = line[hit.end():] if hit else line
            spaced = re.fullmatch(r'\s*[:\-]?\s*(\d{2})\s+(\d{2})(?:\s+(\d{2}))?\s*', content)
            if spaced:
                pieces = [x for x in spaced.groups() if x is not None]
                if len(pieces) == KINDS[current]: groups.append(pieces)
        for pieces in groups:
            kind = 'terno' if len(pieces) == 3 else 'dupla'
            item = (kind, '-'.join(pieces))
            if item not in seen:
                seen.add(item); found.append({'kind': kind, 'value': item[1]})
        remainder = COMBO.sub(' ', line)
        if hit: remainder = remainder[:hit.start()] + ' ' + remainder[hit.end():]
        for match in re.finditer(r'(?<!\d)\d{2,4}(?!\d)', remainder):
            value = match.group()
            kind = {4: 'milhar', 3: 'centena', 2: 'dezena'}[len(value)]
            if current in ('dupla', 'terno'): continue
            if current and kind != current: continue
            item = (kind, value)
            if item not in seen:
                seen.add(item); found.append({'kind': kind, 'value': value})
    return found


def extract_pdf(raw: bytes) -> list[dict]:
    if len(raw) > 8 * 1024 * 1024 or not raw.startswith(b'%PDF-'):
        raise ValueError('Envie um PDF válido de até 8 MiB.')
    from pypdf import PdfReader
    try:
        pdf = PdfReader(BytesIO(raw), strict=True)
        if pdf.is_encrypted or len(pdf.pages) > 20:
            raise ValueError('PDF protegido ou com mais de 20 páginas.')
        text = '\n'.join(page.extract_text() or '' for page in pdf.pages)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('Não foi possível ler o PDF.') from exc
    if not text.strip():
        raise ValueError('PDF sem texto legível; confira o arquivo ou use OCR antes de importar.')
    result = parse_text(text)
    if not result:
        raise ValueError('Nenhum palpite identificado no texto do PDF.')
    return result


def evaluate(predictions: list[dict], prizes: list[str | None], checked: list[bool]) -> list[dict]:
    numbers = [str(n).zfill(4) if n is not None and checked[i] else None for i, n in enumerate(prizes[:5])]
    numbers += [None] * (5 - len(numbers))
    first = numbers[0]
    all_known = all(numbers)
    result = []
    for prediction in predictions:
        kind, value = prediction['kind'], prediction['value']
        if kind not in KINDS: continue
        parts = value.split('-') if kind in ('dupla', 'terno') else [value]
        suffix = {'milhar': 4, 'centena': 3, 'dezena': 2, 'dupla': 2, 'terno': 2}[kind]
        values = [n[-suffix:] if n else None for n in numbers]
        first_match = first is not None and (all(p in values for p in parts) if len(parts) > 1 else first[-suffix:] == value)
        if len(parts) > 1: first_match = first_match and first[-2:] in parts
        other_match = all(p in values for p in parts) if len(parts) > 1 else value in values[1:]
        if first_match: status = '1º lugar - BINGO DA KIARA'
        elif other_match: status = 'Outras posições'
        elif all_known: status = 'Não saiu'
        else: status = 'Aguardando'
        result.append({**prediction, 'status': status, 'bingo': bool(first_match)})
    return result

# Integração com o banco da versão 4: palpites são vinculados à extração.
import json
import uuid
from datetime import datetime
from .core import TZ, parse_time

class Predictions:
    def __init__(self, store):
        self.store=store
        with store.lock, store.db:
            store.db.execute('CREATE TABLE IF NOT EXISTS prediction_batches (id TEXT PRIMARY KEY, event_id TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, items TEXT NOT NULL, visible INTEGER NOT NULL DEFAULT 1, eligible INTEGER NOT NULL DEFAULT 1)')
    def save(self,event_id,items,visible=True):
        event=next((e for e in self.store.events(limit=None) if e['id']==event_id),None)
        if not event or event.get('canceled_at'):raise ValueError('Escolha uma extração válida para os palpites.')
        if type(visible) is not bool:raise ValueError('Visibilidade inválida.')
        if not isinstance(items,list) or not 1<=len(items)<=300:raise ValueError('Revise de 1 a 300 palpites.')
        clean=[]
        for item in items:
            if not isinstance(item,dict):raise ValueError('Palpite inválido.')
            kind,value=item.get('kind'),item.get('value')
            if kind not in KINDS or not isinstance(value,str):raise ValueError('Modalidade de palpite inválida.')
            pattern= r'\d{2}(?:-\d{2}){'+str(KINDS[kind]-1)+'}' if kind in ('dupla','terno') else r'\d{'+str(KINDS[kind])+'}'
            if not re.fullmatch(pattern,value,flags=re.ASCII):raise ValueError('Valor de palpite inválido; preserve os zeros.')
            if kind in ('dupla','terno') and len(set(value.split('-')))!=KINDS[kind]:raise ValueError('Dupla/terno deve usar dezenas distintas.')
            if {'kind':kind,'value':value} not in clean:clean.append({'kind':kind,'value':value})
        stamp=datetime.now(TZ).isoformat(timespec='microseconds')
        with self.store.lock,self.store.db:
            self.store.db.execute('INSERT INTO prediction_batches VALUES (?,?,?,?,?,?) ON CONFLICT(event_id) DO UPDATE SET created_at=excluded.created_at, items=excluded.items, visible=excluded.visible, eligible=excluded.eligible',(uuid.uuid4().hex,event_id,stamp,json.dumps(clean),int(visible),int(not bool(event.get("confirmed_at")))))
            self.store._audit('palpites_registrados',{'event_id':event_id,'count':len(clean),'visible':visible})
        return {'ok':True,'count':len(clean),'late':bool(event.get('confirmed_at'))}
    def visibility(self,event_id,visible):
        if type(visible) is not bool:raise ValueError('Visibilidade inválida.')
        with self.store.lock,self.store.db:self.store.db.execute('UPDATE prediction_batches SET visible=? WHERE event_id=?',(int(visible),event_id))
        return {'ok':True}
    def status(self,public=False):
        events={e['id']:e for e in self.store.events(limit=None)};out=[]
        with self.store.lock:rows=self.store.db.execute('SELECT * FROM prediction_batches ORDER BY created_at DESC LIMIT 30').fetchall()
        for row in rows:
            e=events.get(row['event_id']);items=json.loads(row['items'])
            if not e or (public and (not row['visible'] or self.store.setting('hold') or not self.store.setting('publishing'))):continue
            v=e['verification'];published=(e.get('publication') or {}).get('action') in {'publicado','republicado','corrigido','encerrado'}
            confirmed=v['status'].startswith('confirmado') and published and not e.get('canceled_at')
            late=not bool(row['eligible'])
            results=evaluate(items,v['prizes'] if confirmed and not late else [],[True]*5)
            if late:
                for item in results:item.update(status='Registrado após o resultado',bingo=False)
            out.append({'id':row['id'],'event_id':e['id'],'game':e['game'],'draw_at':e['draw_at'],'label':e['label'],'visible':bool(row['visible']),'registered_at':row['created_at'],'late':late,'items':results,'bingo':any(i['bingo'] for i in results),'confirmed':confirmed,'revision':json.dumps(v['prizes']) if confirmed else None})
        return out
