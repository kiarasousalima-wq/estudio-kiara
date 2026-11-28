"""Ensaio offline. Nunca consulta sites nem escreve no banco da transmissão."""

from __future__ import annotations

import time
from datetime import datetime, timedelta

from kiara3.core import TZ, presentation, reconcile


def event(game, draw):
    return {"id": game, "game": game, "draw_at": draw.isoformat(),
            "label": "SIMULAÇÃO — DADOS FICTÍCIOS", "confirmed_at": None,
            "canceled_at": None, "verification": reconcile([])}


def frames():
    draw = datetime(2026, 11, 26, 9, 20, tzinfo=TZ)
    rio, look = event("rio", draw), event("look", draw)

    def snapshot(title, at, hold=False):
        view = presentation([rio.copy(), look.copy()], at, True, hold)
        return {"title": title, "time": at.strftime("%H:%M"), "phase": view["phase"],
                "events": [(e["game"], e["display"]) for e in view["events"]]}

    yield snapshot("Espera antes de abrir a janela", draw-timedelta(minutes=11))
    yield snapshot("Rio e Look abrem juntas", draw-timedelta(minutes=10))

    rio["verification"] = reconcile([
        {"source_id": "fonte-a", "method": "automatico", "prizes": ["1234"]*5},
        {"source_id": "fonte-b", "method": "automatico", "prizes": ["1234"]*5},
    ])
    rio["confirmed_at"] = (draw+timedelta(minutes=2)).isoformat()
    yield snapshot("Rio confirmado; Look ainda aguarda", draw+timedelta(minutes=2))

    look["verification"] = reconcile([
        {"source_id": "fonte-a", "method": "automatico", "prizes": ["5678"]*5},
        {"source_id": "fonte-b", "method": "automatico", "prizes": ["9999"]*5},
    ])
    yield snapshot("Conflito da Look bloqueia apenas a Look", draw+timedelta(minutes=3))
    look["verification"] = reconcile([
        {"source_id": "fonte-a", "method": "automatico", "prizes": ["5678"]*5},
        {"source_id": "fonte-b", "method": "automatico", "prizes": ["5678"]*5},
    ])
    look["confirmed_at"] = (draw+timedelta(minutes=6)).isoformat()
    yield snapshot("Look corrigida e confirmada", draw+timedelta(minutes=6))
    yield snapshot("Pausa de emergência", draw+timedelta(minutes=8), hold=True)
    yield snapshot("Rio encerra após 20 minutos; Look permanece", draw+timedelta(minutes=23))
    yield snapshot("Ambas retornam à espera", draw+timedelta(minutes=27))


def main():
    print("SIMULAÇÃO OFFLINE — NÚMEROS FICTÍCIOS — NÃO É A TRANSMISSÃO REAL\n")
    for frame in frames():
        status = ", ".join(f"{game}: {display}" for game, display in frame["events"]) or "nenhuma janela ativa"
        print(f"{frame['time']} | {frame['title']} | {frame['phase']} | {status}")
        time.sleep(0.35)
    print("\nEnsaio concluído. Nenhum banco, site ou OBS foi alterado.")


if __name__ == "__main__":
    main()
