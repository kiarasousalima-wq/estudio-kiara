"""Offline, synthetic persistence and supervisor recovery regression."""
import json, os, re, signal, socket, sqlite3, subprocess, sys, tempfile, time, unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from kiara3.storage import Store
from kiara3.backup import make_backup
from kiara3.core import TZ
from kiara3.build_identity import bind_guard

class Recovery(unittest.TestCase):
    def test_guard_does_not_take_live_listener(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));s.listen(1)
            with self.assertRaises(RuntimeError):bind_guard(s.getsockname()[1],recovery=True)
            with socket.create_connection(s.getsockname(),timeout=2):pass
    def test_snapshot_rotation_restore(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);s=Store(d/"db.sqlite3")
            try:
                s.set_setting("hold",True);s.set_setting("publishing",False)
                for i in range(5):
                    s.record_source_status("fixture","ok",f"fixture-{i}")
                    b=make_backup(s,d/"backups",keep=3)
                self.assertEqual(len(list((d/"backups").glob("*.sqlite3"))),3)
                expected=s.audit()
            finally:s.close()
            r=Store(b)
            try:
                self.assertEqual(r.audit(),expected)
                self.assertTrue(r.setting("hold"));self.assertFalse(r.setting("publishing"))
                self.assertEqual(r.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            finally:r.close()
    def test_supervisor_crash_recovery(self):
        import shutil
        src=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            shutil.copytree(src/"kiara3",root/"kiara3",ignore=shutil.ignore_patterns("__pycache__"))
            for n in ("SUPERVISOR_KIARA_R2.py","config.json"):shutil.copy2(src/n,root/n)
            base="http://127.0.0.1:8815"
            def get(path):
                with urlopen(base+path,timeout=2) as r:return json.load(r)
            def post(path,data,token):
                with urlopen(Request(base+path,data=json.dumps(data).encode(),headers={"Content-Type":"application/json","X-Kiara-Token":token}),timeout=4) as r:return json.load(r)
            def ready(old=None):
                deadline=time.monotonic()+35
                while time.monotonic()<deadline:
                    try:
                        h=get("/healthz")
                        if h.get("run_id")!=old and h.get("release")=="KIARA-PC-RECUPERACAO-R2":return h
                    except (OSError,ValueError):pass
                    if p.poll() is not None:break
                    time.sleep(.3)
                self.fail("supervisor did not recover: "+log.read_text(encoding="utf-8",errors="replace")[-1200:])
            log=root/"test.log"
            with log.open("w",encoding="utf-8") as out:
                p=subprocess.Popen([sys.executable,"SUPERVISOR_KIARA_R2.py","--offline","--no-browser"],cwd=root,stdout=out,stderr=subprocess.STDOUT,env={**os.environ,"PYTHONUTF8":"1"},start_new_session=os.name!="nt")
                try:
                    h=ready();time.sleep(2.3)
                    with urlopen(base+"/painel",timeout=4) as r:html=r.read().decode()
                    token=re.search(r'window\.KIARA_TOKEN\s*=\s*["\']([^"\']+)["\']',html).group(1)
                    self.assertTrue(get("/api/state")["hold"]);self.assertFalse(get("/api/state")["publishing"])
                    self.assertTrue(post("/api/settings",{"key":"hold","value":True},token)["ok"])
                    eid=post("/api/events",{"game":"rio","draw_at":datetime.now(TZ).isoformat(),"label":"FIXTURE SEM DADOS REAIS"},token)["id"]
                    audit=get("/api/audit")["items"]
                    pid=int(re.findall(r"Processo próprio iniciado PID (\d+)",log.read_text(encoding="utf-8"))[-1])
                    if os.name=="nt":
                        subprocess.run(["taskkill.exe","/PID",str(pid),"/F"],check=True,capture_output=True)
                    else:os.kill(pid,signal.SIGKILL)
                    h2=ready(h["run_id"]);self.assertEqual(h2["installation_id"],h["installation_id"])
                    self.assertTrue(get("/api/state")["hold"]);self.assertFalse(get("/api/state")["publishing"])
                    self.assertEqual(get("/api/audit")["items"],audit)
                    with closing(sqlite3.connect(root/"dados/kiara.sqlite3")) as db:
                        self.assertEqual(db.execute("SELECT label FROM events WHERE id=?",(eid,)).fetchone()[0],"FIXTURE SEM DADOS REAIS")
                        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                finally:
                    if p.poll() is None:
                        if os.name=="nt":subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
                        else:os.killpg(p.pid,signal.SIGINT)
                    try:p.wait(timeout=8)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=="__main__":unittest.main()
