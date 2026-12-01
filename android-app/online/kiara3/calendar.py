"""Expansão de agenda semanal para eventos datados e auditáveis."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta

from .core import GAMES, TZ, parse_time


def reference_agenda() -> dict:
    """Horários conhecidos de Rio/Look, editáveis pelo operador."""
    slots = {"rio": (9, 11, 14, 16, 18, 21),
             "look": (7, 9, 11, 14, 16, 18, 21, 23)}
    return {"weekly": [{"game": game, "time": f"{hour:02d}:20",
                        "label": f"{'Rio' if game == 'rio' else 'Look'} {hour:02d}:20",
                        "weekdays": [0, 1, 2, 3, 4, 6] if game == "rio" and hour == 18 else list(range(7))}
                       for game, hours in slots.items() for hour in hours],
            "exceptions": [], "extra": []}


def upgrade_reference_agenda(config: dict) -> tuple[dict, bool]:
    """Acrescenta Rio 18h20 só à agenda padrão antiga, sem tocar nas personalizadas."""
    if config.get("schedule_revision", 0) >= 2:
        return config, False
    agenda = config.get("agenda", {})
    current = agenda.get("weekly", [])
    reference = reference_agenda()["weekly"]
    old_default = [row for row in reference if not (row["game"] == "rio" and row["time"] == "18:20")]
    if current != old_default:
        return config, False
    updated = {**config, "agenda": {**agenda, "weekly": reference}, "schedule_revision": 2,
               "schedule_source": "Horários de referência Rio/Look; revise mudanças oficiais no painel"}
    return updated, True


def expand_calendar(config: dict, start: date, days: int = 10) -> list[dict]:
    if not isinstance(config, dict) or not 1 <= days <= 31:
        raise ValueError("Configuração de agenda inválida")
    weekly = config.get("weekly", [])
    exceptions = config.get("exceptions", [])
    extra = config.get("extra", [])
    if not all(isinstance(v, list) for v in (weekly, exceptions, extra)):
        raise ValueError("Listas da agenda inválidas")
    skipped = set()
    for item in exceptions:
        if item.get("action") != "skip":
            raise ValueError("Exceção de agenda desconhecida")
        day = date.fromisoformat(item["date"])
        game = item.get("game", "all")
        if game != "all" and game not in GAMES:
            raise ValueError("Modalidade inválida na exceção")
        skipped.add((day, game))
    rows = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        for item in weekly:
            game = item.get("game")
            if game not in GAMES:
                raise ValueError("Modalidade inválida na agenda")
            weekdays = item.get("weekdays")
            if not isinstance(weekdays, list) or not weekdays or any(type(n) is not int or n < 0 or n > 6 for n in weekdays):
                raise ValueError("Use weekdays de 0 (segunda) a 6 (domingo)")
            if day.weekday() not in weekdays or (day, game) in skipped or (day, "all") in skipped:
                continue
            hour = time.fromisoformat(item.get("time", ""))
            if hour.second or hour.microsecond or hour.tzinfo:
                raise ValueError("Horário semanal deve usar HH:MM")
            label = str(item.get("label", "")).strip()
            if not 1 <= len(label) <= 80:
                raise ValueError("Identificação inválida na agenda")
            draw_at = datetime.combine(day, hour, TZ).isoformat(timespec="seconds")
            rows.append({"game": game, "draw_at": draw_at, "label": label})
    for item in extra:
        game = item.get("game")
        if game not in GAMES:
            raise ValueError("Modalidade inválida na data extra")
        draw = parse_time(item["draw_at"])
        if not start <= draw.date() < start + timedelta(days=days):
            continue
        label = str(item.get("label", "")).strip()
        if not 1 <= len(label) <= 80:
            raise ValueError("Identificação inválida na data extra")
        rows.append({"game": game, "draw_at": draw.isoformat(timespec="seconds"), "label": label})
    unique = {}
    for row in rows:
        key = (row["game"], row["draw_at"])
        if key in unique:
            raise ValueError("Duas extrações da mesma modalidade no mesmo horário")
        row["id"] = uuid.uuid5(uuid.NAMESPACE_URL, "kiara3:" + "|".join(key)).hex[:12]
        unique[key] = row
    return sorted(unique.values(), key=lambda row: (row["draw_at"], row["game"]))
