"""Public read-only HTTPS service behind Render. Independent of PC and OBS."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime
import json, os, threading, time, uuid
from kiara3.core import TZ
from feed import collect, empty_state
from archive import Archive
ARCHIVE=Archive(os.environ.get("DATABASE_URL"))
INSTANCE_ID=uuid.uuid4().hex

LOCK=threading.Lock()
STATE=empty_state(datetime.now(TZ))
LAST_SUCCESS=0.0

def cycle_metric(started, collected, persisted, outcome, archive_status):
    """Local diagnostic only; does not change the public feed or poll rate."""
    return {"event":"feed_cycle", "at":datetime.now(TZ).isoformat(),
            "outcome":outcome, "archive_status":archive_status,
            "collect_ms":round((collected-started)*1000) if collected is not None else None,
            "archive_ms":round((persisted-collected)*1000) if persisted is not None else None,
            "cycle_ms":round((time.monotonic()-started)*1000)}

def run_cycle():
    global STATE,LAST_SUCCESS
    started=time.monotonic()
    collected=persisted=None
    outcome="error"
    archive_status="unknown"
    try:
        fresh=collect()
        collected=time.monotonic()
        updated=ARCHIVE.sync(fresh)
        persisted=time.monotonic()
        with LOCK:
            STATE=updated
            LAST_SUCCESS=time.monotonic()
        outcome="state_updated"
        status=updated.get("archive_status")
        if status in ("persistente","não configurado","temporariamente indisponível"):
            archive_status=status
    except Exception as exc:
        # Do not expose arbitrary exception text or stale prizes.
        with LOCK:
            STATE=empty_state(datetime.now(TZ))
            STATE["feed_status"]="coleta indisponível"
            LAST_SUCCESS=0.0
        print("Feed failure:",type(exc).__name__,flush=True)
    try:
        print(json.dumps(cycle_metric(started,collected,persisted,outcome,archive_status),ensure_ascii=False),flush=True)
    except Exception:
        # Diagnostics must not stop the feed worker.
        pass

def worker():
    while True:
        run_cycle()
        time.sleep(120)

def snapshot():
    with LOCK:
        if LAST_SUCCESS and time.monotonic()-LAST_SUCCESS>300:
            stale=empty_state(datetime.now(TZ))
            stale["feed_status"]="coleta desatualizada"
            return {**stale,"instance_id":INSTANCE_ID}
        return {**STATE,"instance_id":INSTANCE_ID}

def state_for_client(state, calendar_version=""):
    """Negotiate presentation only; never modify the source state or history."""
    out=dict(state)
    legacy=out.pop("_legacy_agenda",None)
    if calendar_version=="2":
        return out
    if legacy is None:
        legacy=[e for e in out.get("agenda",[]) if e.get("game")!="federal"]
    out["agenda"]=legacy
    out["next"]=(legacy[0]["label"]+" · "+legacy[0]["date"]) if legacy else "Sem horário de referência"
    out["agenda_scope"]="Horários de referência do PC, sujeitos a mudanças; sem calendário Federal presumido."
    out.pop("federal_calendar",None)
    return out

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health","/v1/state"):
            self.send_error(404);return
        state=state_for_client(snapshot(),self.headers.get("X-Kiara-Calendar",""))
        body=json.dumps(state,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Vary","X-Kiara-Calendar")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__=="__main__":
    threading.Thread(target=worker,daemon=True,name="public-feed").start()
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8080"))),Handler).serve_forever()
