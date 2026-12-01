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

def worker():
    global STATE,LAST_SUCCESS
    while True:
        try:
            updated=ARCHIVE.sync(collect())
            with LOCK:
                STATE=updated
                LAST_SUCCESS=time.monotonic()
        except Exception as exc:
            # Do not expose arbitrary exception text or stale prizes.
            with LOCK:
                STATE=empty_state(datetime.now(TZ))
                STATE["feed_status"]="coleta indisponível"
                LAST_SUCCESS=0.0
            print("Feed failure:",type(exc).__name__,flush=True)
        time.sleep(120)

def snapshot():
    with LOCK:
        if LAST_SUCCESS and time.monotonic()-LAST_SUCCESS>300:
            stale=empty_state(datetime.now(TZ))
            stale["feed_status"]="coleta desatualizada"
            return {**stale,"instance_id":INSTANCE_ID}
        return {**STATE,"instance_id":INSTANCE_ID}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health","/v1/state"):
            self.send_error(404);return
        body=json.dumps(snapshot(),ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__=="__main__":
    threading.Thread(target=worker,daemon=True,name="public-feed").start()
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8080"))),Handler).serve_forever()
