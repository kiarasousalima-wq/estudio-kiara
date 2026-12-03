"""Non-production R2 soak: temporary local SQLite, no OBS, no voice, no network sources."""
import argparse, concurrent.futures as cf, datetime, hashlib, json, os, pathlib, secrets, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
from contextlib import closing
from pathlib import Path
a=argparse.ArgumentParser()
a.add_argument("archive",type=Path)
a.add_argument("out",type=Path)
a.add_argument("--seconds",type=int,default=7200)
a.add_argument("--interval",type=int,default=10)
args=a.parse_args()
assert args.seconds>0 and 1<=args.interval<=args.seconds
if os.name=="nt":assert os.environ.get("GITHUB_ACTIONS")=="true"
out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
target="http://127.0.0.1:8815"
run=secrets.token_hex(16)
paths=("/healthz","/api/state","/api/obs","/painel","/live")
summary={"duration_requested_s":args.seconds,"interval_s":args.interval,"scope":"Ensaio HTTP local offline, SQLite descartável, sem voz, OBS ou publicação.","status":"init"}
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def dump():
 tmp=out/"report.tmp";tmp.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");tmp.replace(out/"report.json")
def fetch(path):
 start=time.perf_counter()
 try:
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
  with opener.open(target+path,timeout=4) as response:
   data=response.read()
   decoded=json.loads(data) if path in paths[:2] else None
   return (response.status,round((time.perf_counter()-start)*1000,3),decoded)
 except Exception:
  return (None,round((time.perf_counter()-start)*1000,3),None)
def check(root):
 with (out/"server.log").open("w",encoding="utf-8") as stream:
  env={**os.environ,"PYTHONUNBUFFERED":"1"}
  if os.name=="nt":
   cmd=[str(Path(os.environ["SystemRoot"])/"System32/cmd.exe"),"/d","/c","ABRIR_KIARA_R2.bat","--offline","--no-browser"]
  else:
   cmd=[sys.executable,"-m","kiara3.server","--port","8815","--isolated-r2","--offline"]
   env["KIARA_R2_RUN_ID"]=run
  proc=subprocess.Popen(cmd,cwd=root,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,env=env)
  try:
   for _ in range(120):
    if proc.poll() is not None:raise RuntimeError("Launcher terminated")
    h=fetch("/healthz")[2] or {}
    if h.get("release")=="KIARA-PC-RECUPERACAO-R2" and h.get("run_id") and (os.name=="nt" or h["run_id"]==run):break
    time.sleep(.5)
   else:raise RuntimeError("R2 health identity not confirmed")
   run_id=h["run_id"]
   start=time.monotonic()
   summary.update(status="running",started_at=stamp(),launcher="BAT Windows" if os.name=="nt" else "Python Linux",run_id=run_id)
   dump()
   records=[]
   with cf.ThreadPoolExecutor(max_workers=5) as pool,(out/"samples.jsonl").open("w",encoding="utf-8",buffering=1) as f:
    for offset in sorted(set(range(0,args.seconds,args.interval))|{args.seconds}):
     remaining=start+offset-time.monotonic()
     if remaining>0:time.sleep(remaining)
     assert proc.poll() is None,"launcher exited"
     checks=list(pool.map(fetch,paths))
     live=checks[1][2] or {}
     row=dict(elapsed_s=round(time.monotonic()-start,3),same_instance=(checks[0][2] or {}).get("run_id")==run_id,safety=live.get("hold") is True and live.get("publishing") is False and not live.get("events") and not live.get("on_air",{}).get("events"),http=[{"path":p,"status":v[0],"ms":v[1]} for p,v in zip(paths,checks)])
     f.write(json.dumps(row)+"\n");records.append(row)
   with closing(sqlite3.connect((root/"dados"/"kiara.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as c:
    integrity=c.execute("pragma integrity_check").fetchone()[0]
    count=c.execute("select count(*) from events").fetchone()[0]
   ms=sorted(y["ms"] for r in records for y in r["http"])
   gaps=[r["elapsed_s"]-p["elapsed_s"] for p,r in zip(records,records[1:])]
   summary.update(status="completed",elapsed_s=round(time.monotonic()-start,3),cycles=len(records),http_requests=len(ms),p95_ms=ms[int(.95*(len(ms)-1))],http_errors=sum(y["status"]!=200 for r in records for y in r["http"]),all_one_instance=all(r["same_instance"] for r in records),all_safety=all(r["safety"] for r in records),sqlite_integrity=integrity,synthetic_event_count=count,max_gap_s=max(gaps,default=0))
   summary["passed"]=summary["elapsed_s"]>=args.seconds and summary["http_errors"]==0 and summary["all_one_instance"] and summary["all_safety"] and integrity=="ok" and count==0 and summary["max_gap_s"]<=args.interval*2.5
   if not summary["passed"]:raise RuntimeError("Stability acceptance not reached")
  finally:
   if proc.poll() is None:
    if os.name=="nt":
     subprocess.run(["taskkill.exe","/pid",str(proc.pid),"/t","/f"],capture_output=True)
    else:proc.terminate()
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
try:
 assert fetch("/healthz")[0] is None,"loopback port 8815 in use; will not touch it"
 with args.archive.open("rb") as raw:
  summary["zip_sha256"]=hashlib.file_digest(raw,"sha256").hexdigest()
 with tempfile.TemporaryDirectory(prefix="kiara-r2-soak-") as tmp:
  d=Path(tmp).resolve()
  with zipfile.ZipFile(args.archive) as z:
   assert z.testzip() is None, "archive CRC mismatch"
   assert all((d/m.filename).resolve().is_relative_to(d) for m in z.infolist()), "archive outside canonical temporary root"
   z.extractall(d)
  root=d/"ESTUDIO_KIARA_RECUPERACAO_R2"
  assert not (root/"dados").exists()
  check(root)
except Exception as e:
 summary.update(status="failed",passed=False,error=repr(e))
 raise
finally:
 summary["ended_at"]=stamp()
 dump()
 print(json.dumps(summary,ensure_ascii=False),flush=True)
