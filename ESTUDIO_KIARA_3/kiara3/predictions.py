"""Local PDF prediction import and conservative comparison with checked prizes."""
from io import BytesIO
import re
import unicodedata
from .core import ANIMALS, TZ, animal


KINDS = {'milhar': 4, 'centena': 3, 'dezena': 2, 'dupla': 2, 'terno': 3,
         'grupo': 2, 'dupla_grupo': 2, 'terno_grupo': 3}
COMBINATIONS = {'dupla', 'terno', 'dupla_grupo', 'terno_grupo'}
GROUP_KINDS = {'grupo', 'dupla_grupo', 'terno_grupo'}
COMBO = re.compile(r'(?<![\d-])(\d{2})\s*[-/xX]\s*(\d{2})(?:\s*[-/xX]\s*(\d{2}))?(?!\d)')
HEADING = re.compile(
    r'\b(?:milhar(?:es)?\s+(?:e|com)\s+centenas?|ternos?\s+(?:de\s+)?grupos?|TG|'
    r'duplas?\s+(?:de\s+)?(?:passe|grupos?)|ternos?(?:\s+de\s+dezenas?)?|'
    r'duplas?(?:\s+de\s+dezenas?)?|milhar(?:es)?|centenas?|dezenas?|grupos?(?=\s*:))\b', re.I)


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn').lower()


_ANIMAL_GROUPS = {_fold(name): i for i, name in enumerate(ANIMALS, 1)}
_ANIMAL_GROUPS['cachorr'] = 5
_ANIMAL_WORD = re.compile(r'\b(' + '|'.join(sorted(_ANIMAL_GROUPS, key=len, reverse=True)) + r')\b')


def _mode(label):
    if label in ('grupo', 'grupos'): return 'grupo'
    if label == 'tg' or ('terno' in label and 'grupo' in label): return 'terno_grupo'
    if 'dupla' in label and ('passe' in label or 'grupo' in label): return 'dupla_grupo'
    for word, kind in [('terno', 'terno'), ('dupla', 'dupla'), ('milhar', 'milhar'),
                       ('centena', 'centena'), ('dezena', 'dezena')]:
        if word in label: return kind


def _without_nonbets(line, current=None):
    # Mask dates before matching combinations, and ordinals before matching digits.
    line = re.sub(r'(?<!\d)\d{1,2}\s*[/.-]\s*\d{1,2}\s*[/.-]\s*\d{4}(?!\d)', ' ', line)
    # Short slash triples are bets only under an explicit combination heading,
    # including a heading on a previous line. Metadata still describes a date.
    def short_date(match):
        prefix = line[:match.start()]
        headings = list(HEADING.finditer(prefix))
        mode = _mode(headings[-1].group()) if headings else current
        after_heading = prefix[headings[-1].end():] if headings else prefix
        metadata = re.search(r'\b(?:data|dia|ano|edicao|concurso|hora|horario|extracao|sorteio)\b', after_heading)
        return match.group() if mode in COMBINATIONS and not metadata else ' '
    line = re.sub(r'(?<!\d)\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{2}(?!\d)', short_date, line)
    line = re.sub(r'\b\d{1,2}:\d{2}\b|\b\d+\s*[ºª°]', ' ', line)
    line = re.sub(r'\b(?:ano|edicao|concurso|soma|data|hora|horario|extracao|sorteio)\s*[:#-]?\s*\d+', ' ', line)
    return line


def parse_text(text: str) -> list[dict]:
    """Read labelled bets, keeping narrative numbers out of the betting list.

    Group combinations are distinct modalities. Metadata is optional so old
    labelled number lists retain the original kind/value-only contract.
    """
    found, seen = [], set()
    current, derive, context, section = None, False, {}, None

    def add(kind, value, derived=False, metadata=None):
        parts = value.split('-')
        if kind in GROUP_KINDS and any(not 1 <= int(p) <= 25 for p in parts): return
        if kind in COMBINATIONS and (len(parts) != KINDS[kind] or len(set(parts)) != len(parts)): return
        meta = dict(context if metadata is None else metadata)
        if section: meta['section'] = section
        if meta and kind not in COMBINATIONS:
            info = animal(value) if kind != 'grupo' else {'group': int(value), 'name': ANIMALS[int(value)-1]}
            meta.update(animal=info['name'], group=info['group'])
        if derived: meta['derived'] = True
        # Keep the same bet in separate narrated blocks for review; collapse repeats in a block.
        key = (kind, value, meta.get('section'), meta.get('derived', False))
        if key not in seen:
            seen.add(key)
            found.append({'kind': kind, 'value': value, **meta})

    for original in text.splitlines():
        line = _without_nonbets(_fold(original).replace('–', '-').replace('—', '-'), current)
        if not line.strip():
            # PDF/narration often separates a heading and its values by blank lines.
            continue
        if re.match(r'^\s*(data|hora|horario|extracao|sorteio|concurso)\s*:', line): continue
        animal_hit = _ANIMAL_WORD.search(line)
        explicit_group = re.search(r'\bgrupo\s*[:=-]?\s*(\d{1,2})(?!\d)', line)
        headings = list(HEADING.finditer(line))
        group_in_combo = explicit_group and any(
            h.start() <= explicit_group.start() < h.end() and _mode(h.group()) in GROUP_KINDS
            for h in headings)
        if explicit_group and not group_in_combo:
            group = int(explicit_group.group(1))
            if 1 <= group <= 25:
                context = {'animal': ANIMALS[group-1], 'group': group}
                section = f'{ANIMALS[group-1]} (grupo {group:02d})'
                current, derive = None, False
                add('grupo', f'{group:02d}')
        elif animal_hit and not re.search(r'\b(?:soma|confira|bichos)\b', line):
            group = _ANIMAL_GROUPS[animal_hit.group()]
            context = {'animal': ANIMALS[group-1], 'group': group}
            if section != 'Soma do bicho':
                section = f'{ANIMALS[group-1]} (grupo {group:02d})'
            if re.search(r'\b(?:bicho|palpite)\b', line) and not any(_mode(h.group()) == 'grupo' for h in headings):
                current, derive = None, False
                add('grupo', f'{group:02d}')

        if 'soma' in _fold(original) and 'bicho' in line:
            context, section, current, derive = {}, 'Soma do bicho', None, False
            continue
        # Animal = dezena lines in the sum section are explicitly labelled bets.
        animal_number = re.fullmatch(r'\s*(?:o|a)?\s*(' + '|'.join(_ANIMAL_GROUPS) + r')\s+(?:e|:)\s*(\d{2})[.!]?\s*', line)
        if animal_number:
            group = _ANIMAL_GROUPS[animal_number.group(1)]
            add('dezena', animal_number.group(2), metadata={'animal': ANIMALS[group-1], 'group': group})
            current = None
            continue

        if headings:
            for index, heading in enumerate(headings):
                label = heading.group()
                current, derive = _mode(label), ('milhar' in label and 'centena' in label)
                if current == 'grupo' and not animal_hit:
                    context, section = {}, 'Grupos'
                elif current in ('dupla_grupo', 'terno_grupo') and (not context or label == 'tg' or 'passe' in label):
                    context = {}
                    section = 'Duplas de passe' if current == 'dupla_grupo' else 'Ternos de grupo'
                elif not animal_hit and current == 'milhar' and re.search(r'\b(?:aqui|algumas)\b', line):
                    context, section = {}, 'Milhares'
                content = line[heading.end():headings[index+1].start() if index+1 < len(headings) else len(line)]
                _parse_values(content, current, derive, add)
            continue
        if explicit_group: continue
        if current:
            # Continuations must contain only numbers/list punctuation or explicit pair labels.
            plain = re.sub(r'\b(?:primeiro|segundo|terceiro|quarto|quinto|sexto|setimo)\s+par\b', '', line)
            if re.fullmatch(r'[\d\s,;:./xe-]+', plain):
                _parse_values(plain, current, derive, add)
            elif current == 'dupla_grupo' and re.search(r'\bpar\b', line):
                _parse_values(line, current, False, add)
            else:
                current, derive = None, False
        elif re.fullmatch(r'[\d\s,;:./x-]+', line):
            # Compatibility with simple unlabelled number lists.
            _parse_values(line, None, False, add)
    return found


def _parse_values(content, kind, derive, add):
    if kind == 'grupo':
        for match in re.finditer(r'(?<!\w)\d{1,2}(?!\w)', content):
            add('grupo', f'{int(match.group()):02d}')
        return
    if kind in COMBINATIONS or kind is None:
        for match in COMBO.finditer(content):
            parts = [p for p in match.groups() if p is not None]
            expected = KINDS.get(kind, len(parts))
            if len(parts) == expected:
                add(kind or ('terno' if len(parts) == 3 else 'dupla'), '-'.join(parts))
        if kind in COMBINATIONS:
            if not COMBO.search(content):
                spaced = re.fullmatch(r'\s*[:=-]?\s*(\d{2})\s+(\d{2})(?:\s+(\d{2}))?\s*[.!]?\s*', content)
                if spaced:
                    parts = [p for p in spaced.groups() if p is not None]
                    if len(parts) == KINDS[kind]: add(kind, '-'.join(parts))
            return
        content = COMBO.sub(' ', content)
    for match in re.finditer(r'(?<![\w])\d{2,4}(?![\w])', content):
        value = match.group()
        actual = {4: 'milhar', 3: 'centena', 2: 'dezena'}[len(value)]
        if kind and actual != kind and not (derive and actual == 'centena'): continue
        add(actual, value)
        if derive and actual == 'milhar': add('centena', value[-3:], derived=True)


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
    numbers = [str(n).zfill(4) if n is not None and i < len(checked) and checked[i] else None
               for i, n in enumerate(prizes[:5])]
    numbers += [None] * (5 - len(numbers))
    all_known = all(numbers)
    result = []
    for prediction in predictions:
        kind, value = prediction['kind'], prediction['value']
        if kind not in KINDS: continue
        parts = value.split('-') if kind in COMBINATIONS else [value]
        if kind in GROUP_KINDS:
            values = [f"{animal(n)['group']:02d}" if n else None for n in numbers]
        else:
            suffix = {'milhar': 4, 'centena': 3}.get(kind, 2)
            values = [n[-suffix:] if n else None for n in numbers]
        if kind in COMBINATIONS:
            complete = all(p in values for p in parts)
            first_match = complete and values[0] is not None and values[0] in parts
            other_match = complete
        else:
            first_match = values[0] is not None and values[0] == value
            other_match = value in values[1:]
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

class Predictions:
    def __init__(self, store):
        self.store=store
        with store.lock, store.db:
            store.db.execute('CREATE TABLE IF NOT EXISTS prediction_batches (id TEXT PRIMARY KEY, event_id TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, items TEXT NOT NULL, visible INTEGER NOT NULL DEFAULT 1, eligible INTEGER NOT NULL DEFAULT 1)')
    def _ever_confirmed(self, event_id):
        """A source conflict can clear confirmed_at, but cannot reopen betting."""
        event = self.store.db.execute('SELECT confirmed_at FROM events WHERE id=?', (event_id,)).fetchone()
        if event and event['confirmed_at']:
            return True
        if self.store.db.execute('SELECT 1 FROM publication_latest WHERE event_id=?', (event_id,)).fetchone():
            return True
        # Confirmation can precede publication, including while publishing is off.
        rows = self.store.db.execute(
            "SELECT detail FROM audit WHERE action='observacao' AND instr(detail, ?) > 0", (event_id,))
        return any(detail.get('event_id') == event_id and detail.get('status', '').startswith('confirmado')
                   for detail in (json.loads(row['detail']) for row in rows))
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
            pattern= r'\d{2}(?:-\d{2}){'+str(KINDS[kind]-1)+'}' if kind in COMBINATIONS else r'\d{'+str(KINDS[kind])+'}'
            if not re.fullmatch(pattern,value,flags=re.ASCII):raise ValueError('Valor de palpite inválido; preserve os zeros.')
            if kind in COMBINATIONS and len(set(value.split('-')))!=KINDS[kind]:raise ValueError('Dupla/terno deve usar números distintos.')
            if kind in GROUP_KINDS and any(not 1<=int(p)<=25 for p in value.split('-')):raise ValueError('Grupo deve estar entre 01 e 25.')
            entry={'kind':kind,'value':value}
            if 'animal' in item:
                if item['animal'] not in ANIMALS:raise ValueError('Bicho inválido.')
                entry['animal']=item['animal']
            if 'group' in item:
                if type(item['group']) is not int or not 1<=item['group']<=25:raise ValueError('Grupo inválido.')
                entry['group']=item['group']
            if 'section' in item:
                if not isinstance(item['section'],str) or not 1<=len(item['section'])<=120:raise ValueError('Seção inválida.')
                entry['section']=item['section']
            if 'derived' in item:
                if type(item['derived']) is not bool:raise ValueError('Derivação inválida.')
                entry['derived']=item['derived']
            if entry not in clean:clean.append(entry)
        stamp=datetime.now(TZ).isoformat(timespec='microseconds')
        with self.store.lock,self.store.db:
            late = self._ever_confirmed(event_id)
            self.store.db.execute('INSERT INTO prediction_batches VALUES (?,?,?,?,?,?) ON CONFLICT(event_id) DO UPDATE SET created_at=excluded.created_at, items=excluded.items, visible=excluded.visible, eligible=excluded.eligible',(uuid.uuid4().hex,event_id,stamp,json.dumps(clean),int(visible),int(not late)))
            self.store._audit('palpites_registrados',{'event_id':event_id,'count':len(clean),'visible':visible})
        return {'ok':True,'count':len(clean),'late':late}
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
