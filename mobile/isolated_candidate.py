"""Executable isolated Windows homologation. Never opens installed Kiara/OBS.
Uses disposable original 4.2.1 fixture and verified combined backend only.
"""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from kiara3.obs import OBS
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator
from test054412_combined_session import CombinedBackend
from test054416_real_obs import GuardedOBS, require_inactive, PORT, COLLECTION, MANUAL, AUTO
from diagnostico import ts_json, private_mapping, PUBLIC
from session_stability import StableRouteSession, ts_json_utf8
from persistent_console import serve_persistent
from private_candidate_ingress import create_private_candidate

ARCHIVE="OBS-Studio-30.0.2.zip"
URL="https://github.com/obsproject/obs-studio/releases/download/30.0.2/"+ARCHIVE
SHA="960c98edcafeb07a34086cda1791fb8993c8000606b2e4c5171cadcdeb0e6672"
SIZE=149709403

def verified_archive(path):
    if path.stat().st_size!=SIZE:raise RuntimeError("Arquivo OBS com tamanho inesperado")
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=SHA:
            raise RuntimeError("SHA256 do OBS nao confere")
    return path

def archive_path(root):
    path=Path(__file__).resolve().parent/ARCHIVE
    if path.is_file():return verified_archive(path)
    path=root/ARCHIVE
    print("Baixando OBS portatil oficial, sem instalar no Windows.",flush=True)
    with urllib.request.urlopen(URL,timeout=30) as response,path.open("xb") as dest:
        count=0
        while block:=response.read(1024*1024):
            count+=len(block)
            if count>SIZE:raise RuntimeError("Download excedeu tamanho")
            dest.write(block)
    return verified_archive(path)

def extract_verified(path,root):
    root.mkdir()
    with zipfile.ZipFile(verified_archive(path)) as z:
        for info in z.infolist():
            target=(root/info.filename).resolve()
            if not target.is_relative_to(root.resolve()):
                raise RuntimeError("Caminho inesperado")
        z.extractall(root)
    exes=list(root.rglob("obs64.exe"))
    if len(exes)!=1:raise RuntimeError("Executavel OBS inesperado")
    exe=exes[0]
    # The exact archive was already signature-checked by Windows CI.
    escaped=str(exe).replace("'","''")
    script=f"$ErrorActionPreference='Stop'; (Get-AuthenticodeSignature -FilePath '{escaped}').Status.ToString()"
    encoded=base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    # GitHub pwsh can pass a PSModulePath incompatible with Windows PowerShell.
    # Reset only the child process environment; prefer the system executable.
    env=os.environ.copy()
    for key in list(env):
        if key.lower()=="psmodulepath":del env[key]
    system=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    candidates=[system]
    import shutil
    modern=shutil.which("pwsh.exe")
    if modern:candidates.insert(0,Path(modern))
    verified=False
    for shell in candidates:
        if not shell.is_file():continue
        result=subprocess.run([str(shell),"-NoProfile","-NonInteractive","-EncodedCommand",encoded],
                              env=env,capture_output=True,text=True,timeout=60)
        if result.returncode==0:
            # Never retry a completed verification with an invalid signature.
            if result.stdout.strip()!="Valid":raise RuntimeError("Assinatura OBS invalida")
            verified=True
            break
        print("Verificacao Authenticode falhou em",shell.name,"codigo:",result.returncode,flush=True)
        if os.environ.get("GITHUB_ACTIONS")=="true":print(result.stderr[:1500],flush=True)
    if not verified:raise RuntimeError("Nao foi possivel verificar assinatura OBS")
    print("Assinatura OBS: Valid",flush=True)
    return exe

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",PORT))

class OwnedOBS(GuardedOBS):
    def __init__(self,process,password):
        self.process=process
        self.password=password
        self._last_guard_warning=None
        OBS.__init__(self,{"host":"127.0.0.1","port":PORT,
                          "scene_map":{p:AUTO for p in ("espera","resultados","emergencia","encerrada")}})
        self.configure({"password":password})
    def _connect(self):
        # Never fall back to environment password or an unauthenticated OBS.
        if self.process.poll() is not None or not self._enabled or self.config["url"]!=f"ws://127.0.0.1:{PORT}":
            raise RuntimeError("OBS portatil encerrado ou configuracao alterada")
        from websockets.sync.client import connect
        ws=connect(self.config["url"],open_timeout=2,close_timeout=1)
        try:
            hello=json.loads(ws.recv(timeout=2))
            auth=hello.get("d",{}).get("authentication")
            if hello.get("op")!=0 or not isinstance(auth,dict):
                raise RuntimeError("OBS de teste sem desafio de autenticacao")
            secret=base64.b64encode(hashlib.sha256((self.password+auth["salt"]).encode()).digest()).decode()
            answer=base64.b64encode(hashlib.sha256((secret+auth["challenge"]).encode()).digest()).decode()
            ws.send(json.dumps({"op":1,"d":{"rpcVersion":1,"eventSubscriptions":0,"authentication":answer}}))
            if json.loads(ws.recv(timeout=2)).get("op")!=2:raise RuntimeError("OBS de teste recusou autenticacao")
            return ws
        except Exception:
            self._close(ws)
            raise
    def status(self):
        # Preserve every guard and suppress only duplicate terminal messages.
        with self._lock:
            ws=None
            try:
                ws=self._connect()
                scenes=self.check(ws)
                if self._last_guard_warning is not None:
                    print("OBS de ensaio: conexao normalizada.",flush=True)
                self._last_guard_warning=None
                return {"connected":True,"scene":scenes["currentProgramSceneName"],"streaming":False}
            except Exception as exc:
                reason=self._safe_error(exc)
                if reason!=self._last_guard_warning:
                    self._last_guard_warning=reason
                    if reason=="unexpected program scene":
                        print("OBS de ensaio bloqueado: cena fora do teste. Digite M no console para recuperar.",flush=True)
                    else:print("OBS de ensaio bloqueado:",reason,flush=True)
                return {"connected":False,"scene":None,"streaming":False}
            finally:self._close(ws)
    def recover_manual(self):
        # Explicit local recovery only. Never called by the network or worker.
        # Preserve ownership, authentication, collection, inactive output checks.
        with self._lock:
            ws=self._connect()
            try:
                if self._exchange(ws,"GetSceneCollectionList").get("currentSceneCollectionName")!=COLLECTION:
                    raise RuntimeError("wrong OBS collection")
                require_inactive(self,ws)
                scenes=self._exchange(ws,"GetSceneList")
                if not {MANUAL,AUTO}.issubset({x.get("sceneName") for x in scenes.get("scenes",[])}):
                    raise RuntimeError("test scenes absent")
                self._exchange(ws,"SetCurrentProgramScene",{"sceneName":MANUAL})
                if self.check(ws).get("currentProgramSceneName")!=MANUAL:
                    raise RuntimeError("manual recovery not observed")
            finally:self._close(ws)
    def prepare(self):
        deadline=time.monotonic()+75
        while time.monotonic()<deadline:
            try:
                v=self.request("GetVersion")
                break
            except Exception:
                if self.process.poll() is not None:raise RuntimeError("OBS portatil nao iniciou")
                time.sleep(.5)
        else:raise RuntimeError("OBS portatil nao respondeu")
        if v.get("obsVersion")!="30.0.2" or v.get("obsWebSocketVersion")!="5.3.4":
            raise RuntimeError("Versao OBS diferente da homologada")
        ws=self._connect()
        try:require_inactive(self,ws)
        finally:self._close(ws)
        collections=self.request("GetSceneCollectionList")
        if COLLECTION not in collections.get("sceneCollections",[]):
            self.request("CreateSceneCollection",{"sceneCollectionName":COLLECTION})
        else:self.request("SetCurrentSceneCollection",{"sceneCollectionName":COLLECTION})
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            try:
                if self.request("GetSceneCollectionList").get("currentSceneCollectionName")==COLLECTION:break
            except Exception:pass
            time.sleep(.25)
        else:raise RuntimeError("Colecao nao confirmada")
        for name in (MANUAL,AUTO):
            if name not in [s["sceneName"] for s in self.request("GetSceneList")["scenes"]]:
                self.request("CreateScene",{"sceneName":name})
        # Only the just-created test collection, before enabling the bridge.
        ws=self._connect()
        try:
            require_inactive(self,ws)
            if self._exchange(ws,"GetSceneCollectionList").get("currentSceneCollectionName")!=COLLECTION:
                raise RuntimeError("Colecao inesperada")
            self._exchange(ws,"SetCurrentProgramScene",{"sceneName":MANUAL})
            self.check(ws)
        finally:self._close(ws)

class Candidate:
    def __init__(self,root,archive=None):
        self.root=root
        self.process=None;self.fx=None;self.worker=None;self.route=None;self.ingress=None
        try:
            free_port()
            exe=extract_verified(archive or archive_path(root),root/"portable")
            base=exe.parent.parent.parent
            config=base/"config"/"obs-studio"
            config.mkdir(parents=True,exist_ok=False)
            password=secrets.token_urlsafe(24)
            (config/"global.ini").write_text("[General]\nFirstRun=true\n[OBSWebSocket]\nFirstLoad=false\nServerEnabled=true\nServerPort=4465\nAlertsEnabled=false\nAuthRequired=true\nServerPassword="+password+"\n",encoding="ascii")
            self.process=subprocess.Popen([str(exe),"--portable","--multi","--disable-shutdown-check",
                                           "--websocket_port",str(PORT),"--websocket_ipv4_only"],cwd=exe.parent)
            self.obs=OwnedOBS(self.process,password)
            self.obs.prepare()
            self.fx=LocalFixture()
            self.fx.server.obs=self.obs
            self.coordinator=ObsCoordinator(self.fx)
            self.fx.server.obs_coordinator=self.coordinator
            self.backend=CombinedBackend(self.fx,self.coordinator)
            if self.coordinator.manual(MANUAL)!="observed":raise RuntimeError("Cena manual nao confirmada")
            self.worker=threading.Thread(target=self.fx.server._sync_scenes,daemon=True)
            self.worker.start()
        except BaseException:
            self.close()
            raise
    def open(self,login,host,config,port=18793):
        if self.route is not None:raise RuntimeError("Sessao ja iniciada")
        self.route=StableRouteSession(login,host,config,enabled=True,
                                      report=lambda reason: print('Conexao:',reason,flush=True))
        self.route._session._lab.backend=self.backend
        self.ingress=create_private_candidate(self.route,host,self,port)
        key=self.route.issue()
        if not key:raise RuntimeError("Rota privada nao confirmada")
        return key
    def close(self):
        if self.route:self.route.revoke()
        if self.ingress:self.ingress.server_close()
        if self.fx:
            self.fx.server.stop_event.set()
            if self.worker:self.worker.join(10)
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(10)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait(5)
        if self.worker:self.worker.join(5)
        if self.fx:self.fx.close()

def local_config(host):
    status=ts_json_utf8("status","--json")
    if status.get("BackendState")!="Running" or status.get("Self",{}).get("DNSName","").rstrip(".").lower()!=host:
        return {} # explicitly disconnected or wrong host: revoke
    return ts_json_utf8("serve","status","--json")

def main():
    if os.name!="nt":raise RuntimeError("Windows necessario")
    print("HOMOLOGACAO: OBS portatil separado, cenas vazias. Nenhuma alteracao no sistema principal.")
    if input("Iniciar homologacao isolada? [S/N] ").strip().upper()!="S":return
    status=ts_json_utf8("status","--json")
    host=status.get("Self",{}).get("DNSName","").rstrip(".").lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.ts\.net",host):raise RuntimeError("DNS invalido")
    if not private_mapping(local_config(host),host):raise RuntimeError("Rota privada nao confirmada")
    login=input("E-mail Tailscale (NAO a senha): ").strip()
    with tempfile.TemporaryDirectory(prefix="kiara-obs-homologacao-") as tmp:
        c=Candidate(Path(tmp))
        try:
            key=c.open(login,host,lambda:local_config(host))
            print("OBS REAL ISOLADO: cenas KIARA-TESTE-MANUAL e KIARA-TESTE-AUTO.")
            print("Endereco:",f"https://{host}:{PUBLIC}")
            serve_persistent(c,host,key)
        finally:c.close()
    print("Homologacao encerrada. Feche a rota temporaria 8444.")

if __name__=="__main__":
    import isolated_candidate as entry
    try:entry.main()
    except KeyboardInterrupt:print("Encerrado.")
    except Exception as e:
        print("Homologacao interrompida:",type(e).__name__)
        raise SystemExit(1)
