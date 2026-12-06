"""Coleta opcional de feeds JSON configurados pelo operador.

Nenhum site HTML é tratado como fonte confiável sem um adaptador validado.
"""

from __future__ import annotations

from copy import deepcopy
import json
import re
import threading
import time
from html import unescape
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from urllib.parse import urlparse
from urllib.error import URLError
from urllib.request import Request, urlopen

from .core import TZ, normalize_prizes, parse_time

BUILTINS = {
    "bichocerto": {
        "rio": "https://bichocerto.com/resultados/rj/para-todos/",
        "look": "https://bichocerto.com/resultados/lk/look/",
    },
    "bicholoterias": {
        "rio": "https://bicholoterias.com.br/resultado-deu-no-poste/",
        "look": "https://bicholoterias.com.br/resultado-look-loterias-goias/",
    },
    "caixa_federal": {
        "federal": "https://servicebus2.caixa.gov.br/portaldeloterias/api/federal",
    },
}
SLOTS = {"rio": {9: 20, 11: 20, 14: 20, 16: 20, 18: 20, 21: 20},
         "look": {7: 20, 9: 20, 11: 20, 14: 20, 16: 20, 18: 20, 21: 20, 23: 20}}


def upgrade_default_sources(config: dict) -> tuple[dict, bool]:
    """Atualiza apenas o par original, preservando integrações personalizadas."""
    old = [{"id": "bichocerto", "type": "bichocerto"},
           {"id": "bicholoterias", "type": "bicholoterias"}]
    if config.get("sources") != old:
        return config, False
    return {**config, "sources": old + [{"id": "caixa_federal", "type": "caixa_federal"}]}, True


class ResultPending(ValueError):
    """A fonte respondeu, mas ainda não publicou esta extração."""


def _row_text(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def _ordered_prizes(values: dict[int, str], game: str, source: str) -> list[str]:
    if not values or sorted(values) != list(range(1, max(values) + 1)) or max(values) < 5:
        raise ValueError(f"{source} não forneceu cinco prêmios completos em posições seguras")
    return list(normalize_prizes(game, [values[position] for position in sorted(values)]))


def parse_bichocerto(page: str, game: str, draw_at: str) -> list[str]:
    draw = parse_time(draw_at)
    if game not in SLOTS or SLOTS[game].get(draw.hour) != draw.minute:
        raise ValueError("Horário sem correspondência segura no Bicho Certo")
    # Rio aparece dez minutos depois no cabeçalho desse site.
    source_minute = 30 if game == "rio" else draw.minute
    prefix = "LOOK-GO" if game == "look" else {9: "PPT-RJ", 11: "PTM-RJ", 14: "PT-RJ", 16: "PTV-RJ", 18: "PTN-RJ", 21: "COR-RJ"}[draw.hour]
    expected = f"{prefix} {draw.hour:02d}:{source_minute:02d}"
    date = draw.strftime("%d/%m/%Y")
    for segment in re.split(r'<div class="col-lg-4 mb-4"', page)[1:]:
        title = re.search(r'card-title p-0 text-light">Resultado ([^<]+)</h5>', segment)
        found_date = re.search(r'<p class="text-light small mb-0">(\d{2}/\d{2}/\d{4})', segment)
        if title and found_date and title.group(1).strip() == expected and found_date.group(1) == date:
            table = re.search(r'<table\b[^>]*>(.*?)</table>', segment, re.S)
            if not table:
                raise ValueError("Tabela do Bicho Certo ausente")
            values = {}
            for attrs, body in re.findall(r'<tr\b([^>]*)>(.*?)</tr>', table.group(1), re.S):
                # O mesmo HTML traz outra extração de 10 posições, inclusive
                # outros 6º/7º. O quadro p7 usa soma e centena publicadas.
                if re.search(r'\bid=["\'][^"\']*-p10_\d+["\']', attrs):
                    continue
                cells = re.findall(r'<td\b[^>]*>(.*?)</td>', body, re.S)
                label = re.fullmatch(r'([1-7])[º°]', _row_text(cells[0])) if cells else None
                if not label:
                    continue
                position = int(label.group(1))
                links = re.findall(r'consulta/(milhar|centena)/\?[mc]=(\d+)(?=[&"\'])', body)
                if len(links) != 1 or position in values:
                    raise ValueError("Posição ambígua ou repetida no Bicho Certo")
                kind, value = links[0]
                if kind == "centena" and position != 7:
                    raise ValueError("Centena fora do 7º prêmio no Bicho Certo")
                if (kind == "centena" and len(value) != 3) or (kind == "milhar" and len(value) != 4):
                    raise ValueError("Formato de prêmio inválido no Bicho Certo")
                values[position] = value
            return _ordered_prizes(values, game, "Bicho Certo")
    raise ResultPending("Extração ainda não publicada no Bicho Certo para essa data e horário")


def parse_bicholoterias(page: str, game: str, draw_at: str) -> list[str]:
    draw = parse_time(draw_at)
    if game not in SLOTS or SLOTS[game].get(draw.hour) != draw.minute:
        raise ValueError("Horário sem correspondência segura no Bicho Loterias")
    date = draw.date().isoformat()
    for match in re.finditer(r'<section\s+([^>]*?data-ajax-quadrante-index="\d+"[^>]*?)>', page, re.S):
        attrs = match.group(1)
        slot = re.search(r'data-ajax-slot-base="([^"]+)"', attrs)
        slot_date = re.search(r'data-ajax-data-alvo="([^"]+)"', attrs)
        result = re.search(r'data-ajax-tem-resultado="([^"]+)"', attrs)
        if not (slot and slot_date and result):
            continue
        slot_name = slot.group(1)
        hour = re.match(r'(\d{1,2}) Horas', slot_name)
        if not hour or int(hour.group(1)) != draw.hour or slot_date.group(1) != date or result.group(1) != "1":
            continue
        if "10º" in slot_name or (game == "rio" and draw.hour == 21 and "Corujinha" not in slot_name):
            continue
        end = page.find("</section>", match.end())
        if end < 0:
            continue
        values = {}
        for body in re.findall(r'<tr\b[^>]*>(.*?)</tr>', page[match.end():end], re.S):
            label = re.search(r'<td\b[^>]*class="premio"[^>]*>(.*?)</td>', body, re.S)
            number = re.search(r'<td\b[^>]*class="milhar"[^>]*>(.*?)</td>', body, re.S)
            position = re.fullmatch(r'([1-7])[º°]', _row_text(label.group(1))) if label else None
            if not position:
                continue
            index = int(position.group(1))
            value = _row_text(number.group(1)) if number else ""
            if index in values:
                raise ValueError("Posição repetida no Bicho Loterias")
            # O site exibe a soma completa (ex.: 33239) no 6º. A
            # milhar publicada pelo Bicho Certo é 3239. Nunca calcular
            # prêmios a partir dos anteriores nem truncar sem esse rótulo.
            if index == 6 and len(value) == 5 and value.isascii() and value.isdigit():
                if not re.search(r'\bSoma\b', _row_text(body), re.I):
                    raise ValueError("6º de cinco algarismos sem rótulo Soma")
                value = value[-4:]
            values[index] = value
        return _ordered_prizes(values, game, "Bicho Loterias")
    raise ResultPending("Extração ainda não publicada no Bicho Loterias para essa data e horário")


def fetch_page(url: str) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; EstudioKiara/3.0)",
                                "Accept": "text/html,application/xhtml+xml"})
    with urlopen(req, timeout=8) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Página externa excessivamente grande")
    return raw.decode("utf-8", errors="replace")


def parse_caixa_federal(payload: dict, draw_at: str) -> list[str]:
    """Aceita bilhetes oficiais completos apenas da data da extração."""
    draw = parse_time(draw_at)
    if not isinstance(payload, dict) or payload.get("tipoJogo") != "LOTERIA_FEDERAL":
        raise ValueError("Resposta da Caixa não é da Federal")
    try:
        day = datetime.strptime(payload["dataApuracao"], "%d/%m/%Y").date()
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Data da Federal inválida") from exc
    if day != draw.date():
        raise ResultPending("A Caixa ainda não publicou a Federal desta data")
    if type(payload.get("numero")) is not int or payload["numero"] <= 0:
        raise ValueError("Concurso Federal inválido")
    prizes = payload.get("listaDezenas")
    if (not isinstance(prizes, list) or len(prizes) != 5 or
            any(not isinstance(v, str) or len(v) != 6 or not v.isascii() or not v.isdigit() for v in prizes)):
        raise ValueError("A Caixa não forneceu cinco bilhetes completos")
    return prizes


def fetch_caixa() -> dict:
    url = BUILTINS["caixa_federal"]["federal"]
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (EstudioKiara/3.0)",
                                "Accept": "application/json"})
    with urlopen(req, timeout=8) as response:
        if response.headers.get("Content-Type", "").split(";")[0] != "application/json":
            raise ValueError("A Caixa não retornou JSON")
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("Resposta da Caixa acima do limite")
    return json.loads(raw)


def validate_sources(sources):
    if not isinstance(sources, list):
        raise ValueError("sources deve ser uma lista")
    ids, hosts = set(), set()
    for source in sources:
        sid, url = source.get("id", ""), source.get("url", "")
        if not isinstance(sid, str) or not 2 <= len(sid) <= 64 or not all(c.isascii() and (c.isalnum() or c in "-_.") for c in sid):
            raise ValueError("Identificação de fonte inválida")
        sid = sid.lower()
        kind = source.get("type", "json")
        if kind in BUILTINS:
            url = next(iter(BUILTINS[kind].values()))
        elif kind != "json":
            raise ValueError("Tipo de fonte desconhecido")
        parsed = urlparse(url)
        if not sid or sid in ids or parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Cada fonte requer id único e URL HTTPS")
        if parsed.hostname in hosts:
            raise ValueError("Duas fontes não podem usar o mesmo domínio")
        ids.add(sid)
        hosts.add(parsed.hostname)


def retry_timeout(operation):
    """One bounded retry only for a transport timeout, not invalid data or HTTP errors."""
    try:
        return operation()
    except (TimeoutError, URLError) as exc:
        if not isinstance(exc, TimeoutError) and not isinstance(exc.reason, TimeoutError):
            raise
        time.sleep(0.5)
        return operation()


class Poller:
    def __init__(self, store, sources):
        validate_sources(sources)
        self.store = store
        self.sources = sources
        self.health = {s["id"]: {"status": "não consultada", "events": {}} for s in sources}
        self.lock = threading.Lock()
        self.run_lock = threading.Lock()
        self.last_cycle_seconds = None

    def status(self):
        with self.lock:
            return deepcopy(self.health)

    def _set_health(self, sid, event_id, status, now, detail=None, verification=None):
        with self.lock:
            previous = self.health.get(sid, {"events": {}})
            prior_event = previous.get("events", {}).get(event_id, {})
            before = prior_event.get("status")
            item = {"status": status, "at": now.isoformat()}
            if status == "ok":
                item["last_ok_at"] = item["at"]
            elif prior_event.get("last_ok_at"):
                item["last_ok_at"] = prior_event["last_ok_at"]
            if detail:
                item["detail"] = detail[:160]
            if verification:
                item["verification"] = verification
            self.health[sid] = {**item, "events": {**previous.get("events", {}), event_id: item}}
        if before != status:
            self.store.record_source_status(sid, status, detail, event_id)

    def poll_once(self):
        with self.run_lock:
            return self._poll_once()

    def _poll_once(self):
        now = datetime.now(TZ)
        pending = [e for e in self.store.events(limit=None)
                   if not e.get("canceled_at")
                   and now - timedelta(minutes=90) <= parse_time(e["draw_at"]) <= now + timedelta(minutes=10)]
        jobs = {}
        for event in pending:
            # Uma página por fonte/modalidade serve todas as extrações da janela.
            for source in self.sources:
                kind = source.get("type", "json")
                if kind in BUILTINS and event["game"] not in BUILTINS[kind]:
                    continue
                key = (source["id"], event["game"] if kind in BUILTINS else event["id"])
                jobs.setdefault(key, {"source": source, "events": []})["events"].append(event)

        def fetch(job):
            source, event = job["source"], job["events"][0]
            kind = source.get("type", "json")
            if kind in BUILTINS:
                if kind == "caixa_federal":
                    return fetch_caixa()
                return fetch_page(BUILTINS[kind][event["game"]])
            url = source["url"].replace("{event_id}", event["id"])
            req = Request(url, headers={"User-Agent": "EstudioKiara/3.0", "Accept": "application/json"})
            with urlopen(req, timeout=6) as response:
                if response.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("Resposta não é JSON")
                raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError("Resposta excessivamente grande")
            return json.loads(raw)

        if jobs:
            with ThreadPoolExecutor(max_workers=min(4, len(jobs))) as pool:
                futures = {pool.submit(retry_timeout, lambda job=job: fetch(job)): job for job in jobs.values()}
                for future in as_completed(futures):
                    job = futures[future]
                    sid = job["source"]["id"]
                    kind = job["source"].get("type", "json")
                    try:
                        data = future.result()
                    except Exception as exc:
                        for event in job["events"]:
                            self._set_health(sid, event["id"], "falha", now, detail=str(exc))
                        continue
                    for event in job["events"]:
                        try:
                            if kind in BUILTINS:
                                if kind == "caixa_federal":
                                    prizes = parse_caixa_federal(data, event["draw_at"])
                                else:
                                    parser = parse_bichocerto if kind == "bichocerto" else parse_bicholoterias
                                    prizes = parser(data, event["game"], event["draw_at"])
                            else:
                                if (data.get("event_id") != event["id"] or
                                        data.get("game") != event["game"] or
                                        parse_time(data.get("draw_at", "")) != parse_time(event["draw_at"])):
                                    raise ValueError("Identificação da extração não confere")
                                prizes = data["prizes"]
                            verification = self.store.add_observation(event["id"], sid, "automatico", prizes)
                            self._set_health(sid, event["id"], "ok", now, verification=verification["status"])
                            # A mesma passagem deve retirar uma publicação
                            # quando uma fonte muda qualquer posição, inclusive 6/7.
                            self.store.sync_publications()
                        except ResultPending as exc:
                            self._set_health(sid, event["id"], "aguardando", now, detail=str(exc))
                        except Exception as exc:
                            self._set_health(sid, event["id"], "falha", now, detail=str(exc))
        self.last_cycle_seconds = (datetime.now(TZ) - now).total_seconds()
        return len(jobs)

    def run(self, stop_event):
        while not stop_event.is_set():
            try:
                self.poll_once()
                with self.lock:
                    self.health.pop("_motor", None)
            except Exception as exc:
                with self.lock:
                    self.health["_motor"] = {"status": "falha", "detail": str(exc)[:160],
                                              "at": datetime.now(TZ).isoformat(), "events": {}}
            now = datetime.now(TZ)
            near = any(not e.get("canceled_at") and
                       -timedelta(minutes=15) <= parse_time(e["draw_at"]) - now <= timedelta(minutes=10) and
                       not e["verification"]["status"].startswith("confirmado")
                       for e in self.store.events(limit=None))
            # Consulta rápida durante a publicação; reduz o ritmo fora da janela.
            stop_event.wait(3 if near else 12)
