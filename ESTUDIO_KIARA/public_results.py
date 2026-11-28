"""Bounded readers for two public result pages; observations are not official results."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
import re


URLS = {
    ('resultadofacil', 'rio'): 'https://www.resultadofacil.com.br/resultados-pt-rio-de-hoje',
    ('resultadofacil', 'look'): 'https://www.resultadofacil.com.br/resultados-look-loterias-de-hoje',
    ('bichocerto', 'rio'): 'https://bichocerto.com/resultados/rj/para-todos/',
    ('bichocerto', 'look'): 'https://bichocerto.com/resultados/lk/look/',
}
MAX_BYTES = 512 * 1024


class SourceError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def open_page(url, timeout):
    request = Request(url, headers={'Accept': 'text/html', 'User-Agent': 'Kiara-Resultados/1.0'})
    return build_opener(NoRedirect()).open(request, timeout=timeout)


def fetch(provider, market):
    url = URLS[(provider, market)]
    try:
        with open_page(url, 8) as response:
            if response.headers.get('content-type', '').split(';')[0].strip().lower() != 'text/html':
                raise SourceError('A fonte não retornou HTML.')
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise SourceError('Página acima do limite de leitura.')
            return raw.decode('utf-8')
    except (OSError, URLError, UnicodeError) as exc:
        raise SourceError('Não foi possível consultar a página pública.') from exc


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    data: str = ''

    def descendants(self, tag=None):
        for child in self.children:
            if tag is None or child.tag == tag:
                yield child
            yield from child.descendants(tag)

    def text(self):
        if self.tag in ('script', 'style'):
            return ''
        return ' '.join([self.data, *(child.text() for child in self.children)]).strip()


class Tree(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('root')
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].data += ' ' + data


@dataclass(frozen=True)
class Observation:
    provider: str
    market: str
    date: str
    time: str
    prizes: tuple[str, ...]
    url: str


def _time(heading):
    match = re.search(r'\b([01]?\d|2[0-3])(?::([0-5]\d)|h([0-5]\d)?)\b', heading, re.I)
    if not match:
        raise SourceError('Horário da extração ausente.')
    return f'{int(match[1]):02d}:{match[2] or match[3] or "00"}'


def _date(text):
    match = re.search(r'\b([0-3]\d/[01]\d/20\d\d)\b', text)
    if not match:
        raise SourceError('Data da extração ausente.')
    try:
        return datetime.strptime(match[1], '%d/%m/%Y').date().isoformat()
    except ValueError as exc:
        raise SourceError('Data da extração inválida.') from exc


def _prizes(table, number_column):
    found = {}
    for row in table.descendants('tr'):
        cells = [n for n in row.children if n.tag == 'td']
        if len(cells) <= number_column:
            continue
        position = re.fullmatch(r'([1-5])\s*[º°]', re.sub(r'\s+', ' ', cells[0].text()))
        if not position:
            continue
        number = re.fullmatch(r'\d{4}', cells[number_column].text())
        if not number or int(position[1]) in found:
            return ()
        found[int(position[1])] = number[0]
    count = len(found)
    return tuple(found[n] for n in range(1, count + 1)) if count and set(found) == set(range(1, count + 1)) else ()


def parse_page(html, provider, market):
    if (provider, market) not in URLS:
        raise SourceError('Fonte desconhecida.')
    parser = Tree()
    parser.feed(html)
    observations = []
    for card in parser.root.descendants('div'):
        if provider == 'resultadofacil':
            if 'col-sm-6' not in (card.attrs.get('class') or '').split() and 'rf-primeiro-card' not in (card.attrs.get('class') or '').split():
                continue
            heading = next(card.descendants('h2'), None)
            date_node = heading
            number_column = 1
        else:
            if not (card.attrs.get('id') or '').startswith('div_display_'):
                continue
            heading = next((h for h in card.descendants('h5') if 'card-title' in (h.attrs.get('class') or '').split()), None)
            date_node = next(card.descendants('p'), None)
            number_column = 2
        table = next(card.descendants('table'), None)
        if not heading or not date_node or not table:
            continue
        title = re.sub(r'\s+', ' ', heading.text()).strip()
        valid = (bool(re.match(r'^PT-RIO\b', title, re.I)) if provider == 'resultadofacil' else
                 bool(re.match(r'^Resultado (?:PPT|PTM|PTV|PTN|PT|COR)-RJ\b', title, re.I))) if market == 'rio' else bool(re.match(r'^(?:Resultado )?LOOK\b', title, re.I))
        if not valid:
            continue
        try:
            prizes = _prizes(table, number_column)
            if prizes:
                observations.append(Observation(provider, market, _date(date_node.text()), _time(title), prizes, URLS[(provider, market)]))
        except SourceError:
            continue
    return observations


def match_event(observation, events):
    hour, minute = map(int, observation.time.split(':'))
    selected = []
    for event in events:
        market = market_from_label(event['label'])
        if market != observation.market or event['date'] != observation.date or event['digits'] != 4 or event['slots'] < len(observation.prizes):
            continue
        eh, em = map(int, event['time'].split(':'))
        if abs((eh * 60 + em) - (hour * 60 + minute)) <= 45:
            selected.append(event)
    return selected[0] if len(selected) == 1 else None


def market_from_label(label):
    label = label.strip().upper()
    if re.search(r'ENSAIO|TESTE|HIST[ÓO]RICO', label):
        return None
    return 'rio' if re.match(r'^(?:PT[- ]?RIO|RIO)\b', label) else 'look' if re.match(r'^LOOK\b', label) else None


def active_markets(events, now):
    local = now.astimezone(timezone(timedelta(hours=-3)))
    active = set()
    for event in events:
        market = market_from_label(event['label'])
        if not market or event['digits'] != 4:
            continue
        scheduled = datetime.fromisoformat(event['date']+'T'+event['time']).replace(tzinfo=local.tzinfo)
        age = (local - scheduled).total_seconds()
        if -120 <= age <= 45 * 60:
            active.add(market)
    return active
