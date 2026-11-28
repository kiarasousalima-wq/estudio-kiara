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
