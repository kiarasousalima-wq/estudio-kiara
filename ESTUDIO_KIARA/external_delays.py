"""Public Bicho Certo delay ranking, separate from results and local history."""

from datetime import datetime, timedelta
from urllib.parse import urlencode, unquote_plus
from urllib.request import Request
import json
import re
import unicodedata

import historical
from public_results import Tree, NoRedirect, build_opener


URL = 'https://bichocerto.com/estatisticas/atrasados/grupo/load/'
PAGE = 'https://bichocerto.com/estatisticas/atrasados/grupo/'
MARKETS = {'rio': ('rj', 'PT Rio de Janeiro'), 'look': ('lk', 'Look Goiás')}
MAX_BYTES = 128 * 1024
FRESH_MINUTES = 15


class DelayError(ValueError):
    pass


def fetch(market):
    if market not in MARKETS:
        raise DelayError('Mercado desconhecido.')
    data = urlencode({'l': MARKETS[market][0], 'e': 'all', 'et': 'Todas', 'p': '1'}).encode()
    request = Request(URL, data=data, headers={
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'text/html', 'User-Agent': 'Kiara-Atrasados/1.0',
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            if response.headers.get('content-type', '').split(';')[0].strip().lower() != 'text/html':
                raise DelayError('O portal não retornou HTML.')
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise DelayError('Resposta acima do limite.')
            return raw.decode('utf-8')
    except (OSError, UnicodeError) as exc:
        raise DelayError('Não foi possível consultar os atrasados.') from exc


def _fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold()) if not unicodedata.combining(c))


def parse(html, market):
    if market not in MARKETS:
        raise DelayError('Mercado desconhecido.')
    tree = Tree()
    tree.feed(html)
    card = next((n for n in tree.root.descendants('div') if n.attrs.get('id') == 'div_display'), None)
    if card is None or MARKETS[market][1] not in card.text() or '1º Prêmio no Geral' not in card.text():
        raise DelayError('Quadro público esperado ausente.')
    tables = list(card.descendants('table'))
    if len(tables) != 1:
        raise DelayError('Tabela de atrasados ausente ou ambígua.')
    names = {number: name for number, name in enumerate(historical.NAMES, 1)}
    rows = list(tables[0].descendants('tr'))
    if len(rows) != 25:
        raise DelayError('Ranking incompleto.')
    ranking = []
    groups = set()
    for position, row in enumerate(rows, 1):
        cells = [n for n in row.children if n.tag == 'td']
        if len(cells) != 1:
            raise DelayError('Linha de ranking inválida.')
        text = re.sub(r'\s+', ' ', cells[0].text())
        badge = next(cells[0].descendants('span'), None)
        rank = re.match(r'\s*(\d{1,2})[º°]', badge.text()) if badge else None
        group = re.search(r'\b(0[1-9]|1\d|2[0-5])\s*-\s*', text)
        anchor = next(cells[0].descendants('a'), None)
        if not rank or int(rank[1]) != position or not group or anchor is None:
            raise DelayError('Linha de ranking inválida.')
        number = int(group[1])
        if number in groups or _fold(anchor.text().strip()) != _fold(names[number]):
            raise DelayError('Grupo repetido ou animal incoerente.')
        groups.add(number)
        days = re.search(r'\b(\d+)\s+dias?', text, re.I)
        if 'atrasado há' in text and days:
            age = int(days[1])
        elif re.search(r'\bsaiu\b', text, re.I) and re.search(r'\bontem\b', text, re.I):
            age = 1
        elif re.search(r'\bsaiu\b', text, re.I) and re.search(r'\bhoje\b', text, re.I):
            age = 0
        else:
            raise DelayError('Tempo de atraso ausente.')
        if age > 36500 or (ranking and age > ranking[-1]['days']):
            raise DelayError('Ordem de atraso inválida.')
        ranking.append({'group': number, 'animal': names[number], 'days': age})
    if groups != set(range(1, 26)):
        raise DelayError('Ranking de grupos incompleto.')
    for button in card.descendants('button'):
        decoded = unquote_plus(button.attrs.get('onclick', ''))
        match = re.search(r'Dados de (\d{2}/\d{2}/20\d{2}) (\d{2}:\d{2})', decoded)
        if match:
            try:
                source_time = datetime.strptime(match[1] + ' ' + match[2], '%d/%m/%Y %H:%M').replace(tzinfo=historical.TZ)
            except ValueError as exc:
                raise DelayError('Data do portal inválida.') from exc
            return {'market': market, 'source_time': source_time.isoformat(), 'ranking': ranking}
    raise DelayError('Horário de atualização do portal ausente.')


def initialize(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS delays_config(
        id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL,mode TEXT NOT NULL,
        interval_seconds INTEGER NOT NULL,last_check TEXT);
    INSERT OR IGNORE INTO delays_config VALUES(1,1,'auto',300,NULL);
    CREATE TABLE IF NOT EXISTS delays_cache(
        market TEXT PRIMARY KEY,source_time TEXT,fetched_at TEXT,ranking TEXT,
        checked_at TEXT,error TEXT);''')
    for market in MARKETS:
        c.execute('INSERT OR IGNORE INTO delays_cache(market) VALUES(?)', (market,))


def save(c, parsed, now):
    source_time = datetime.fromisoformat(parsed['source_time'])
    if source_time > now + timedelta(minutes=5) or now - source_time > timedelta(minutes=FRESH_MINUTES):
        raise DelayError('Dados do portal fora do prazo de atualização.')
    c.execute('''UPDATE delays_cache SET source_time=?,fetched_at=?,ranking=?,checked_at=?,error=NULL
        WHERE market=?''', (parsed['source_time'], now.isoformat(), json.dumps(parsed['ranking'], ensure_ascii=False),
                          now.isoformat(), parsed['market']))


def failure(c, market, now, reason):
    c.execute('UPDATE delays_cache SET checked_at=?,error=? WHERE market=?',
              (now.isoformat(), reason[:200], market))


def status(c, now):
    cfg = c.execute('SELECT * FROM delays_config WHERE id=1').fetchone()
    markets = []
    for row in c.execute('SELECT * FROM delays_cache ORDER BY market'):
        source_time = datetime.fromisoformat(row['source_time']) if row['source_time'] else None
        fresh = bool(source_time and -300 <= (now - source_time).total_seconds() <= FRESH_MINUTES * 60)
        markets.append({'market': row['market'], 'source_time': row['source_time'],
                        'checked_at': row['checked_at'], 'fresh': fresh, 'error': row['error']})
    return {'enabled': bool(cfg['enabled']), 'mode': cfg['mode'],
            'interval_seconds': cfg['interval_seconds'], 'last_check': cfg['last_check'],
            'source': 'Bicho Certo · 1º prêmio no geral', 'markets': markets}


def cards(c, now):
    mode = c.execute('SELECT mode FROM delays_config WHERE id=1').fetchone()[0]
    selected = ('rio', 'look') if mode == 'auto' else (mode,)
    result = []
    for market in selected:
        row = c.execute('SELECT * FROM delays_cache WHERE market=?', (market,)).fetchone()
        if not row or not row['ranking'] or not row['source_time']:
            continue
        source_time = datetime.fromisoformat(row['source_time'])
        if not -300 <= (now - source_time).total_seconds() <= FRESH_MINUTES * 60:
            continue
        result.append({'label': market.upper(), 'time': '', 'status': 'external',
                       'source': 'Bicho Certo', 'source_url': PAGE + '?l=' + MARKETS[market][0],
                       'source_time': row['source_time'], 'units': 'dias',
                       'top5': [{'group': r['group'], 'animal': r['animal'], 'days': r['days']}
                                for r in json.loads(row['ranking'])[:5]]})
    return result
