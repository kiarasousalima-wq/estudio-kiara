"""Read-only projection of publicly published results, using desktop parsers.
No private data, no manual controls, no wagers, no inferred prizes.
Current results are rebuilt from public pages; persistence is handled separately.
"""
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from kiara3.core import TZ, reconcile, parse_time
from kiara3.calendar import reference_agenda, expand_calendar
from kiara3.sources import (BUILTINS, fetch_page, fetch_caixa, parse_bichocerto,
                            parse_bicholoterias, parse_caixa_federal, ResultPending)

from federal import URLS as FEDERAL_URLS, select as select_federal, official as official_federal

HTML_SOURCES = {"bichocerto": parse_bichocerto, "bicholoterias": parse_bicholoterias}
LABELS = {"bichocerto": "Bicho Certo", "bicholoterias": "Bicho Loterias", "caixa_federal": "CAIXA", "resultadofacil":"Resultado Fácil"}
JOBS = [(source, game) for source in HTML_SOURCES for game in ("rio", "look")] + [("caixa_federal", "federal"), ("bicholoterias", "federal"), ("resultadofacil", "federal")]

def schedule(now):
    return expand_calendar(reference_agenda(), now.date()-timedelta(days=1), 4)

def public_item(event, prizes, sources, status):
    draw = parse_time(event["draw_at"])
    return {"game":event["game"],"label":event["label"],"date":draw.strftime("%d/%m/%Y %H:%M"),
            "draw_at":draw.isoformat(),"prizes":list(prizes),"sources":[LABELS[s] for s in sources],
            "status":status}

def position_check_item(event, verified):
    """Existing PC reconciliation, represented without promoting partial rows to history.
    Only a confirmed position with two distinct recognised origins can carry a value.
    The current whole-draw conflict gate is preserved.
    """
    if event["game"] not in ("rio", "look"):
        raise ValueError("Unsupported incremental game")
    by_position = {p["position"]:p for p in verified.get("positions", [])}
    conflict = verified.get("status") == "conflito"
    positions = []
    for index in range(1, 8):
        p = by_position.get(index, {})
        origins = sorted(set(p.get("sources", [])) & set(HTML_SOURCES))
        value = p.get("value")
        valid = (isinstance(value, str) and value.isascii() and value.isdigit() and
                 len(value) in ({3, 4} if index == 7 else {4}))
        confirmed = not conflict and p.get("status") == "confirmado" and len(origins) >= 2 and valid
        status = "confirmed" if confirmed else "conflict" if p.get("status") == "conflito" else "withheld" if conflict else "pending"
        positions.append({"position":index, "status":status, "value":value if confirmed else None,
                          "sources":[LABELS[s] for s in origins] if confirmed else []})
    count = sum(p["status"] == "confirmed" for p in positions)
    draw = parse_time(event["draw_at"])
    return {"game":event["game"],"label":event["label"],"date":draw.strftime("%d/%m/%Y %H:%M"),
            "draw_at":draw.isoformat(),"position_state":"conflict" if conflict else "complete" if count == 7 else "partial",
            "positions":positions, "confirmed_count":count}

# Explicit monthly Federal dates, never an inferred weekly draw.
# CAIXA schedule dated 11/11/2026; subject to official revisions.
# https://www.caixa.gov.br/Downloads/caixa-loterias/Cronograma_12_Dezembro_2026.pdf
FEDERAL_DEC_2026 = ((2,20),(6,11),(9,20),(13,11),(16,20),(20,11),(23,20))

def federal_calendar(now, caixa_payload=None):
    # The monthly bulletin is authoritative for December, including excluded dates.
    # Other months may use an explicitly dated contest in the existing CAIXA response.
    # Never extrapolate a future weekly calendar, nor make another request.
    dates = {}
    if (now.year,now.month)==(2026,12):
        for day,hour in FEDERAL_DEC_2026:
            slot=datetime(2026,12,day,hour,tzinfo=TZ)
            dates[slot.date()]={"game":"federal","label":"Federal · cronograma CAIXA",
                                "draw_at":slot.isoformat(timespec="seconds")}
    try:
        contest,last,_=official_federal(caixa_payload,now)
    except (ValueError,TypeError,KeyError):
        return list(dates.values())
    candidates=[]
    if 0 <= (now.date()-last.date()).days <= 14:
        candidates.append(last)
    try:
        number=caixa_payload.get("numeroConcursoProximo")
        next_date=datetime.strptime(caixa_payload["dataProximoConcurso"],"%d/%m/%Y").replace(tzinfo=TZ)
        if (type(number) is int and number==contest+1 and
                0 < (next_date.date()-last.date()).days <= 31 and
                0 <= (next_date.date()-now.date()).days <= 31):
            candidates.append(next_date)
    except (ValueError,TypeError,KeyError):
        pass
    for day in candidates:
        if (day.year,day.month)==(2026,12):
            continue
        hour={2:20,6:11}.get(day.weekday())
        if hour is None:
            continue
        slot=day.replace(hour=hour,minute=0,second=0,microsecond=0)
        dates.setdefault(slot.date(),{"game":"federal","label":"Federal · data CAIXA / horário editorial",
                                     "draw_at":slot.isoformat(timespec="seconds")})
    return sorted(dates.values(),key=lambda e:e["draw_at"])

def empty_state(now, caixa_payload=None):
    official=federal_calendar(now,caixa_payload)
    reference=schedule(now)
    def agenda_for(events):
        future=[e for e in events if parse_time(e["draw_at"])>now][:28]
        return [{"game":e["game"],"label":e["label"] if e["game"]=="federal" else e["label"]+" · referência","date":parse_time(e["draw_at"]).strftime("%d/%m/%Y %H:%M"),"draw_at":e["draw_at"]} for e in future]
    # Older clients interpret Federal date-only results as midnight; keep their
    # original Rio/Look agenda while the calendar-aware client opts in.
    legacy_agenda=agenda_for(reference)
    events=sorted(reference+official,key=lambda e:(e["draw_at"],e["game"]))
    agenda=agenda_for(events)
    next_label=(agenda[0]["label"]+" · "+agenda[0]["date"]) if agenda else "Sem horário de referência"
    return {"schema":1,"service":"kiara-online","ready":True,"live":[],"history":[],"position_checks":[],"agenda":agenda,
            "next":next_label,"federal_calendar":official,"_legacy_agenda":legacy_agenda,"feed_mode":"public_readonly","feed_status":"consultando","checked_at":None,
            "source_health":{},"history_scope":"Resultados disponíveis nas páginas consultadas; sem arquivo permanente.",
            "agenda_scope":("Rio/Look: referência do PC. Federal: cronograma CAIXA de dezembro/2026, de 11/11/2026, sujeito a alterações; datas adicionais explicitamente informadas pela CAIXA usam horário editorial." if (now.year,now.month)==(2026,12) else
                            "Rio/Look: referência do PC. Federal: datas explicitamente informadas pela CAIXA; horário editorial, não calendário mensal completo." if official else
                            "Horários de referência do PC, sujeitos a mudanças; sem calendário Federal confirmado para o mês.")}

def project(now, data, errors=None, *, include_position_checks=False):
    state=empty_state(now,data.get(("caixa_federal","federal")))
    errors=errors or {}
    health={f"{s}/{g}":{"status":"indisponível" if (s,g) not in data else "consultado",
                         "name":LABELS[s],"game":g} for s,g in JOBS}
    results=[]
    withdrawals=[]
    checks=[]
    for event in schedule(now):
        game=event["game"]
        if parse_time(event["draw_at"])>now:continue
        observations=[]
        for source,parser in HTML_SOURCES.items():
            key=source,game
            if key not in data:continue
            try:
                prizes=parser(data[key],game,event["draw_at"])
                observations.append({"source_id":source,"method":"automatico","prizes":prizes})
            except ResultPending:
                continue
            except (ValueError,TypeError,KeyError):
                health[f"{source}/{game}"]["status"]="formato não validado"
        verified=reconcile(observations)
        if include_position_checks and observations and 0 <= (now-parse_time(event["draw_at"])).total_seconds() < 90*60:
            checks.append(position_check_item(event, verified))
        if verified["status"]=="conflito":withdrawals.append([game,parse_time(event["draw_at"]).isoformat()])
        if verified.get("prizes") and verified["status"]=="confirmado_automatico":
            results.append(public_item(event,verified["prizes"],verified["sources"],"Conferido em duas fontes"))
    federal=select_federal(data,now,health)
    if federal is not None:results.append(federal)
    from federal import conflicts as federal_conflicts
    withdrawals.extend(federal_conflicts(data,now))
    for item in results:
        for source in item["sources"]:
            for key,info in health.items():
                if info["name"]==source and info["game"]==item["game"] and info["status"]=="consultado":
                    info["status"]="resultado validado"
    results.sort(key=lambda e:e["draw_at"],reverse=True)
    latest={}
    for item in results:latest.setdefault(item["game"],item)
    checks.sort(key=lambda e:e["draw_at"],reverse=True)
    state.update(live=list(latest.values()),history=results[:60],position_checks=checks,withdrawals=withdrawals,source_health=health,checked_at=now.isoformat(),
                 feed_status="resultados disponíveis" if results else "sem resultados verificados")
    return state

def collect(now=None):
    now=now or datetime.now(TZ)
    data={};errors={}
    def request(key):
        source,game=key
        if source=="caixa_federal":return fetch_caixa()
        if game=="federal":return fetch_page(FEDERAL_URLS[source])
        return fetch_page(BUILTINS[source][game])
    with ThreadPoolExecutor(max_workers=5) as pool:
        pending={key:pool.submit(request,key) for key in JOBS}
        for key,future in pending.items():
            try:data[key]=future.result()
            except Exception as exc:errors[key]=type(exc).__name__
    return project(now,data,errors)
