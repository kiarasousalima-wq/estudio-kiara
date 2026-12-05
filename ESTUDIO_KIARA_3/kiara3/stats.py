"""Ranking externo supervisionado; nunca confunde atraso com previsão."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import re
import threading
import unicodedata
from datetime import datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .core import ANIMALS, TZ

BASE = "https://bichocerto.com/estatisticas/atrasados/grupo/"
NAMES = {"rio": ("rj", "PT Rio de Janeiro"),
         "look": ("lk", "Look Goiás"),
         "federal": ("fd", "Loteria Federal")}


class RankingHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []
        self.rows = []
        self.row = None
        self.in_table = 0
        self.tables = 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.in_table += 1
            self.tables += 1
        elif tag == "tr" and self.in_table == 1:
            self.row = []

    def handle_data(self, data):
        part = " ".join(data.split())
        if part:
            self.text.append(part)
            if self.row is not None:
                self.row.append(part)

    def handle_endtag(self, tag):
        if tag == "tr" and self.row is not None:
            self.rows.append(" ".join(self.row))
            self.row = None
        elif tag == "table" and self.in_table:
            self.in_table -= 1


def _plain(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name)
                   if not unicodedata.combining(c)).casefold()


def parse_ranking(html: str, game: str) -> list[dict]:
    if game not in NAMES:
        raise ValueError("Modalidade desconhecida")
    parser = RankingHTML()
    parser.feed(html)
    heading = " ".join(parser.text)
    if (parser.tables != 1 or parser.in_table or len(parser.rows) != 25 or
            "OS GRUPOS MAIS ATRASADOS" not in heading or
            NAMES[game][1] not in heading or "1º Prêmio no Geral" not in heading):
        raise ValueError("Ranking externo incompleto ou fora do escopo geral")
    out = []
    for pos, row in enumerate(parser.rows, 1):
        match = re.search(r"(\d{1,2})º\s+.*?\b(\d{2})\s*-\s*([A-Za-zÀ-ÿ]+)\s+"
                          r"(?:atrasado há\s+(\d{1,5})\s+dias?|saiu\s+(hoje|ontem))", row, re.I)
        if not match or int(match[1]) != pos:
            raise ValueError("Posição do ranking externo inválida")
        group = int(match[2])
        if not 1 <= group <= 25 or _plain(match[3]) != _plain(ANIMALS[group - 1]):
            raise ValueError("Animal do ranking externo inválido")
        days = int(match[4]) if match[4] else (0 if match[5].lower() == "hoje" else 1)
        if group in {item["group"] for item in out} or (out and days > out[-1]["days"]):
            raise ValueError("Ranking externo duplicado ou fora de ordem")
        out.append({"group": group, "name": ANIMALS[group - 1], "days": days})
    return out[:5]


def fetch_ranking(game: str, opener=urlopen) -> dict:
    if game not in NAMES:
        raise ValueError("Modalidade desconhecida")
    code = NAMES[game][0]
    request = Request(BASE + "load/",
                      data=urlencode({"l": code, "e": "all", "et": "Geral", "p": "1"}).encode(),
                      headers={"User-Agent": "Mozilla/5.0 (EstudioKiara/3.0)",
                               "Accept": "text/html", "Content-Type": "application/x-www-form-urlencoded",
                               "X-Requested-With": "XMLHttpRequest", "Referer": BASE + "?l=" + code})
    with opener(request, timeout=8) as response:
        url = urlsplit(response.geturl())
        if url.scheme != "https" or url.hostname not in {"bichocerto.com", "www.bichocerto.com"} or url.path != "/estatisticas/atrasados/grupo/load/":
            raise ValueError("Redirecionamento inesperado no ranking externo")
        raw = response.read(100_001)
    if len(raw) > 100_000:
        raise ValueError("Ranking externo acima do limite")
    items = parse_ranking(raw.decode("utf-8-sig"), game)
    return {"status": "externo", "scope": "geral · 1º prêmio", "unit": "dias",
            "items": items, "source": BASE + "?l=" + code,
            "checked_at": datetime.now(TZ).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(raw).hexdigest()}


def validate_history_snapshot(game, snapshot):
    """Accept only the existing parser's exact, bounded historical format."""
    if game not in NAMES or not isinstance(snapshot, dict):
        raise ValueError("Histórico externo inválido")
    if (snapshot.get("status") != "externo" or snapshot.get("scope") != "geral · 1º prêmio"
            or snapshot.get("unit") != "dias"
            or snapshot.get("source") != BASE + "?l=" + NAMES[game][0]
            or not isinstance(snapshot.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", snapshot["sha256"])):
        raise ValueError("Origem ou formato do histórico externo inválido")
    checked = snapshot.get("checked_at")
    if not isinstance(checked, str) or len(checked) > 40:
        raise ValueError("Data do histórico externo inválida")
    stamp = datetime.fromisoformat(checked)
    if stamp.tzinfo is None or stamp.utcoffset() is None or stamp > datetime.now(TZ):
        raise ValueError("Data do histórico externo inválida")
    items = snapshot.get("items")
    if not isinstance(items, list) or len(items) != 5:
        raise ValueError("Histórico externo incompleto")
    seen = set()
    previous_days = 100000
    clean_items = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Item histórico inválido")
        group, days = item.get("group"), item.get("days")
        if (type(group) is not int or not 1 <= group <= 25 or group in seen
                or item.get("name") != ANIMALS[group - 1]
                or type(days) is not int or not 0 <= days <= 99999
                or days > previous_days):
            raise ValueError("Item histórico inválido")
        seen.add(group)
        previous_days = days
        clean_items.append({"group": group, "name": ANIMALS[group - 1], "days": days})
    return {"status": "externo", "scope": "geral · 1º prêmio", "unit": "dias",
            "items": clean_items, "source": snapshot["source"], "checked_at": checked,
            "sha256": snapshot["sha256"]}


class StatsFeed:
    def __init__(self, store=None):
        self.lock = threading.Lock()
        self.data = {game: {"status": "aguardando", "items": []} for game in NAMES}
        self.last_valid = {}
        self.store = store
        self.refresh_lock = threading.Lock()
        self.history_storage = {}
        if store is not None:
            for game in NAMES:
                try:
                    saved = store.load_external_ranking_history(game)
                    if saved is not None:
                        self.last_valid[game] = validate_history_snapshot(game, saved)
                        self.history_storage[game] = "persistido"
                    else:
                        self.history_storage[game] = "sem_historico"
                except Exception:
                    # A damaged/unreadable cache must not prevent startup.
                    self.history_storage[game] = "indisponivel"

    def status(self):
        with self.lock:
            result = deepcopy(self.data)
            last_valid = deepcopy(self.last_valid)
            history_storage = dict(self.history_storage)
        now = datetime.now(TZ)
        for game, item in result.items():
            if item["status"] == "externo" and now - datetime.fromisoformat(item["checked_at"]) > timedelta(minutes=15):
                item["status"] = "desatualizado"
                item["items"] = []
            if item["status"] != "externo" and game in last_valid:
                # Historical only: never put stale items back into current ranking.
                item["last_valid"] = last_valid[game]
                item["last_valid"]["status"] = "historico_externo"
            if game in history_storage:
                item["history_storage"] = history_storage[game]
        return result

    def refresh(self):
        # Do not race a manual refresh against the background worker.
        with self.refresh_lock:
            for game in NAMES:
                storage_status = None
                try:
                    result = fetch_ranking(game)
                    if self.store is not None:
                        result = validate_history_snapshot(game, result)
                        try:
                            self.store.save_external_ranking_history(game, result)
                            storage_status = "persistido"
                        except Exception:
                            # A disk failure cannot erase a valid reading in memory.
                            storage_status = "somente_memoria"
                except Exception as exc:
                    result = {"status": "falha", "items": [], "detail": str(exc)[:160]}
                with self.lock:
                    self.data[game] = result
                    if result.get("status") == "externo":
                        self.last_valid[game] = deepcopy(result)
                    if storage_status is not None:
                        self.history_storage[game] = storage_status

    def run(self, stop_event):
        while not stop_event.is_set():
            self.refresh()
            stop_event.wait(300)
