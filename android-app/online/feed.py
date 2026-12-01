"""Read-only projection of publicly published results, using desktop parsers.
No private data, no manual controls, no wagers, no inferred prizes.
Free hosting has no durable historical storage. Rebuild from source pages each cycle.
"""
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from kiara3.core import TZ, reconcile, parse_time
from kiara3.calendar import reference_agenda, expand_calendar
from kiara3.sources import (BUILTINS, fetch_page, fetch_caixa, parse_bichocerto,
                            parse_bicholoterias, parse_caixa_federal, ResultPending)

HTML_SOURCES = {"bichocerto": parse_bichocerto, "bicholoterias": parse_bicholoterias}
LABELS = {"bichocerto": "Bicho Certo", "bicholoterias": "Bicho Loterias", "caixa_federal": "CAIXA"}
JOBS = [(source, game) for source in HTML_SOURCES for game in ("rio", "look")] + [("caixa_federal", "federal")]

def schedule(now):
    return expand_calendar(reference_agenda(), now.date()-timedelta(days=1), 4)

def public_item(event, prizes, sources, status):
    draw = parse_time(event["draw_at"])
    return {"game":event["game"],"label":event["label"],"date":draw.strftime("%d/%m/%Y %H:%M"),
            "draw_at":draw.isoformat(),"prizes":list(prizes),"sources":[LABELS[s] for s in sources],
            "status":status}

def empty_state(now):
    future=[e for e in schedule(now) if parse_time(e["draw_at"])>now][:28]
    agenda=[{"game":e["game"],"label":e["label"]+" · referência","date":parse_time(e["draw_at"]).strftime("%d/%m/%Y %H:%M"),"draw_at":e["draw_at"]} for e in future]
    next_label=(agenda[0]["label"]+" · "+agenda[0]["date"]) if agenda else "Sem horário de referência"
    return {"schema":1,"service":"kiara-online","ready":True,"live":[],"history":[],"agenda":agenda,
            "next":next_label,"feed_mode":"public_readonly","feed_status":"consultando","checked_at":None,
            "source_health":{},"history_scope":"Resultados disponíveis nas páginas consultadas; sem arquivo permanente.",
            "agenda_scope":"Horários de referência do PC, sujeitos a mudanças; sem calendário Federal presumido."}

def project(now, data, errors=None):
    state=empty_state(now)
    errors=errors or {}
    health={f"{s}/{g}":{"status":"indisponível" if (s,g) not in data else "consultado",
                         "name":LABELS[s],"game":g} for s,g in JOBS}
    results=[]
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
        if verified.get("prizes") and verified["status"]=="confirmado_automatico":
            results.append(public_item(event,verified["prizes"],verified["sources"],"Conferido em duas fontes"))
    key=("caixa_federal","federal")
    if key in data:
        try:
            official=data[key]
            day=datetime.strptime(official["dataApuracao"],"%d/%m/%Y").replace(tzinfo=TZ)
            if day.date()>now.date():raise ValueError("Data futura")
            prizes=parse_caixa_federal(official,day.isoformat())
            # Only the date is supplied by this endpoint. Do not invent a draw time.
            results.append({"game":"federal","label":"Federal · concurso "+str(official["numero"]),
                            "date":day.strftime("%d/%m/%Y"),"draw_at":day.isoformat(),
                            "prizes":prizes,"sources":["CAIXA"],"status":"Fonte oficial CAIXA"})
        except (ValueError,TypeError,KeyError):
            health["caixa_federal/federal"]["status"]="formato não validado"
    for item in results:
        for source in item["sources"]:
            for key,info in health.items():
                if info["name"]==source and info["game"]==item["game"] and info["status"]=="consultado":
                    info["status"]="resultado validado"
    results.sort(key=lambda e:e["draw_at"],reverse=True)
    latest={}
    for item in results:latest.setdefault(item["game"],item)
    state.update(live=list(latest.values()),history=results[:60],source_health=health,checked_at=now.isoformat(),
                 feed_status="resultados disponíveis" if results else "sem resultados verificados")
    return state

def collect(now=None):
    now=now or datetime.now(TZ)
    data={};errors={}
    def request(key):
        source,game=key
        if source=="caixa_federal":return fetch_caixa()
        return fetch_page(BUILTINS[source][game])
    with ThreadPoolExecutor(max_workers=5) as pool:
        pending={key:pool.submit(request,key) for key in JOBS}
        for key,future in pending.items():
            try:data[key]=future.result()
            except Exception as exc:errors[key]=type(exc).__name__
    return project(now,data,errors)
