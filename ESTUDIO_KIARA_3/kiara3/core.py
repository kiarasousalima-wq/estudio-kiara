"""Regras puras para resultados e apresentação da transmissão."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    TZ = ZoneInfo("America/Fortaleza")
except ZoneInfoNotFoundError:
    # O Windows nem sempre distribui a base IANA. Fortaleza usa UTC-3.
    TZ = timezone(timedelta(hours=-3), "America/Fortaleza")
GAMES = {"rio": "Rio", "look": "Look Goiás", "federal": "Federal"}
ANIMALS = (
    "Avestruz", "Águia", "Burro", "Borboleta", "Cachorro",
    "Cabra", "Carneiro", "Camelo", "Cobra", "Coelho",
    "Cavalo", "Elefante", "Galo", "Gato", "Jacaré",
    "Leão", "Macaco", "Porco", "Pavão", "Peru",
    "Touro", "Tigre", "Urso", "Veado", "Vaca",
)
ANIMAL_IMAGES = (
    "avestruz", "aguia", "burro", "borboleta", "cachorro", "cabra",
    "carneiro", "camelo", "cobra", "coelho", "cavalo", "elefante",
    "galo", "gato", "jacare", "leao", "macaco", "porco", "pavao",
    "peru", "touro", "tigre", "urso", "veado", "vaca",
)


def parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Informe data e horário com fuso, por exemplo -03:00")
    return dt.astimezone(TZ)


def normalize_prizes(game: str, values: list[str]) -> tuple[str, ...]:
    if game not in GAMES:
        raise ValueError("Modalidade desconhecida")
    if not isinstance(values, list) or len(values) != 5:
        raise ValueError("Informe exatamente os cinco prêmios")
    digits = 6 if game == "federal" else 4
    prizes = tuple(str(v).strip() for v in values)
    if any(len(v) != digits or not v.isascii() or not v.isdigit() for v in prizes):
        raise ValueError(f"Cada prêmio deve ter exatamente {digits} algarismos")
    return prizes


def animal(number: str) -> dict:
    end = int(number[-2:])
    group = 25 if end == 0 else (end - 1) // 4 + 1
    return {"group": group, "name": ANIMALS[group - 1], "image": ANIMAL_IMAGES[group - 1]}


def reconcile(observations: list[dict]) -> dict:
    """Toda divergência bloqueia; duas origens distintas e concordantes liberam."""
    if not observations:
        return {"status": "aguardando", "prizes": None, "sources": []}
    sources = {row["source_id"] for row in observations}
    results = {tuple(row["prizes"]) for row in observations}
    if len(results) > 1:
        return {"status": "conflito", "prizes": None, "sources": sorted(sources)}
    if len(sources) < 2:
        return {"status": "pendente", "prizes": None, "sources": sorted(sources)}
    methods = {row.get("method", "manual") for row in observations}
    status = "confirmado_automatico" if methods == {"automatico"} else "confirmado_manual"
    return {"status": status, "prizes": list(next(iter(results))), "sources": sorted(sources)}


def presentation(events: list[dict], now: datetime, publishing: bool, hold: bool) -> dict:
    if hold:
        return {"phase": "emergencia", "events": [], "next": None}
    now = now.astimezone(TZ)
    active = []
    future = []
    for event in events:
        draw = parse_time(event["draw_at"])
        if event.get("canceled_at"):
            if draw - timedelta(minutes=10) <= now < draw + timedelta(minutes=90):
                active.append({**event, "display": "cancelado"})
            continue
        status = event["verification"]["status"]
        confirmed = status.startswith("confirmado")
        confirmed_at = event.get("confirmed_at")
        end = max(draw, parse_time(confirmed_at)) + timedelta(minutes=20) if confirmed_at else None
        if confirmed and publishing and end and draw - timedelta(minutes=10) <= now < min(end, draw + timedelta(minutes=90)):
            active.append({**event, "display": "resultado"})
        elif confirmed and end and now >= end:
            continue
        elif confirmed and not publishing and end and draw - timedelta(minutes=10) <= now < min(end, draw + timedelta(minutes=90)):
            active.append({**event, "display": "publicacao_desligada"})
        elif draw - timedelta(minutes=10) <= now < draw + timedelta(minutes=90):
            if status == "conflito":
                display = "conflito"
            elif any(event.get("provisional") or []):
                display = "provisorio" if publishing else "publicacao_desligada"
            elif now >= draw + timedelta(minutes=30):
                display = "atrasado"
            else:
                display = "aguardando"
            active.append({**event, "display": display})
        elif draw > now:
            future.append(event)
    active.sort(key=lambda e: (e["draw_at"], e["game"]))
    future.sort(key=lambda e: e["draw_at"])
    phase = "resultados" if any(e["display"] in {"resultado", "provisorio"} for e in active) else "espera"
    return {"phase": phase, "events": active, "next": future[0] if future else None}


def on_air(presented: dict, now: datetime, focus_game: str = "auto") -> dict:
    """Seleciona Rio/Look por minuto; o comando manual tem prioridade."""
    if focus_game not in {"auto", *GAMES}:
        raise ValueError("Foco de transmissão inválido")
    events = presented["events"]
    games = [g for g in ("rio", "look", "federal") if any(e["game"] == g for e in events)]
    if not games:
        return {"game": None, "events": [], "mode": focus_game}
    if focus_game != "auto":
        game = focus_game if focus_game in games else None
    elif "rio" in games and "look" in games:
        fresh = []
        for event in events:
            if event["game"] not in {"rio", "look"} or event.get("display") not in {"resultado", "provisorio"}:
                continue
            published = ((event.get("publication") or {}).get("at") if event.get("display") == "resultado"
                         else max((p["entered_at"] for p in event.get("provisional", []) if p), default=None))
            if published:
                age = (now.astimezone(TZ) - parse_time(published)).total_seconds()
                if 0 <= age < 15:
                    fresh.append((published, event["game"]))
        game = max(fresh)[1] if fresh else ("rio", "look")[int(now.timestamp() // 60) % 2]
    else:
        game = games[0]
    shown = [e for e in events if e["game"] == game]
    shown.sort(key=lambda e: e["draw_at"], reverse=True)
    return {"game": game, "events": shown[:1], "mode": focus_game}


def historical_results(events: list[dict], publishing: bool) -> list[dict]:
    """Published, still verified results for the Results screen, including prior days."""
    if not publishing:
        return []
    valid = []
    for event in events:
        verification = event.get("verification") or {}
        publication = event.get("publication") or {}
        if (not event.get("canceled_at") and verification.get("status", "").startswith("confirmado")
                and verification.get("prizes") and publication.get("action") in
                {"publicado", "republicado", "corrigido", "encerrado"}):
            valid.append({**event, "display": "resultado", "historical": True})
    valid.sort(key=lambda event: event["draw_at"], reverse=True)
    return valid[:60]
