"""Windows-only LAN homologation, isolated desktop and owned portable OBS.
No production paths, tokens, Tailscale, router or firewall modifications.
"""
import os
import socket
import tempfile
import threading
import subprocess
import shutil
import time
from pathlib import Path
from contextlib import contextmanager
from isolated_candidate import Candidate, archive_path, verified_archive, ARCHIVE
from guarded_lan import GuardedLanLab
from pairing_lan import Simulation, local_ip
from test011_isolated_tls_obs import FixtureAdapter, FixtureControl
from test012_android_obs import ObsReadHandler
from test054416_real_obs import MANUAL

class HomologationLan(GuardedLanLab):
    def __init__(self,root,candidate,host):
        if os.name!="nt" or type(candidate) is not Candidate or candidate.process.poll() is not None:
            raise RuntimeError("Windows e OBS portatil isolado obrigatorios")
        adapter=FixtureAdapter(candidate.fx,candidate.coordinator)
        super().__init__(root,Simulation(),host) # DPAPI real
        self.sim=adapter
        self.control_enabled=False
        self.control=FixtureControl(self,adapter)
        self.RequestHandlerClass=ObsReadHandler
    def set_control(self,enabled):
        if type(enabled) is not bool:raise ValueError("boolean required")
        with self.lock:
            self.control.clear()
            self.control_enabled=enabled
    def revoke(self):
        with self.lock:
            self.set_control(False)
            super().revoke()

def recover_local_manual(server,candidate):
    # Disable remote commands and invalidate outstanding tickets before recovery.
    with server.lock:
        server.set_control(False)
        with candidate.coordinator.lock:
            candidate.obs.recover_manual()
            if candidate.coordinator.manual(MANUAL)!="observed":
                raise RuntimeError("Cena manual nao confirmada")
    return True

def private_host():
    # No external data transfer: UDP connect determines default route locally.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1",9))
        return local_ip(sock.getsockname()[0])

@contextmanager
def run_server(root,candidate,host):
    server=HomologationLan(root,candidate,host)
    thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.05},daemon=True)
    thread.start()
    try:yield server
    finally:
        server.set_control(False)
        server.shutdown()
        server.server_close()
        thread.join(8)
        if thread.is_alive():raise RuntimeError("Servidor de ensaio nao encerrou")

@contextmanager
def disposable_root():
    # Windows may briefly hold portable OBS files after the process exits.
    # Retry only removal of the directory that this invocation created.
    root=Path(tempfile.mkdtemp(prefix="kiara-mobile012-")).resolve()
    try:yield root
    finally:
        for attempt in range(20):
            try:
                shutil.rmtree(root)
                break
            except FileNotFoundError:
                if not root.exists():break
                if attempt==19:raise
                time.sleep(.5)
            except PermissionError:
                if attempt==19:raise
                time.sleep(.5)

def close_owned_candidate(candidate,root):
    # Stop automation before terminating the OBS process tree we launched.
    # Never use an image-name kill or touch another running OBS.
    try:
        candidate.fx.server.stop_event.set()
        if candidate.worker:candidate.worker.join(10)
        proc=candidate.process
        if proc is not None and proc.poll() is None:
            exe=Path(proc.args[0]).resolve()
            if exe.name.lower()!="obs64.exe" or not exe.is_relative_to((root/"portable").resolve()):
                raise RuntimeError("OBS portatil inesperado")
            taskkill=Path(os.environ["SystemRoot"])/"System32"/"taskkill.exe"
            result=subprocess.run([str(taskkill),"/PID",str(proc.pid),"/T","/F"],
                                  capture_output=True,timeout=15)
            if result.returncode==0:
                proc.wait(10)
    finally:
        candidate.close()

def main():
    if os.name!="nt":raise RuntimeError("Windows necessario")
    print("KIARA MOBILE 0.12 - HOMOLOGACAO ISOLADA")
    print("Nao execute durante a live. Somente cenas vazias do OBS portatil serao alteradas.")
    if input("Iniciar ensaio separado? [S/N] ").strip().upper()!="S":return
    host=private_host()
    state=Path(os.environ["LOCALAPPDATA"])/"Kiara"/"Mobile012Homologacao"
    state.mkdir(parents=True,exist_ok=True)
    cached=state/ARCHIVE
    with disposable_root() as root:
        if not cached.exists():
            archive=archive_path(root)
            # Persist verified download, never an unverified or partial file.
            staging=state/(ARCHIVE+".partial")
            with staging.open("xb") as out,archive.open("rb") as src:shutil.copyfileobj(src,out)
            verified_archive(staging)
            os.replace(staging,cached)
        c=Candidate(root,verified_archive(cached))
        try:
            with run_server(state/"identity",c,host) as s:
                print("OBS portatil pronto. Rede local:",host)
                print("P = parear uma vez | H = habilitar | D = desabilitar | M = cena manual | R = revogar | S = sair")
                while True:
                    action=input("Kiara> ").strip().upper()
                    if action=="S":break
                    if action=="P":
                        try:print("Codigo de 5 minutos (copie somente no celular):",s.new_payload())
                        except RuntimeError:print("Ja existe autorizacao ou revogacao pendente. Revogue primeiro se necessario.")
                    elif action=="H":
                        if s.digest is None or s.revocation_fault:
                            print("Pareie o celular antes de habilitar.")
                        elif input("Digite ENSAIO para habilitar os controles isolados: ").strip()=="ENSAIO":
                            s.set_control(True);print("Controles de ensaio habilitados.")
                    elif action=="D":s.set_control(False);print("Controles desabilitados.")
                    elif action=="M":
                        try:
                            recover_local_manual(s,c)
                            print("Cena manual confirmada. Controles remotos desabilitados; use H para habilitar.",flush=True)
                        except Exception:
                            print("Recuperacao recusada. Confira a colecao KIARA-HOMOLOGACAO e mantenha as saidas inativas. Controles bloqueados.",flush=True)
                    elif action=="R" and input("Digite REVOGAR: ").strip()=="REVOGAR":
                        try:s.revoke();print("Autorizacao revogada.")
                        except OSError:print("Revogacao persistente nao confirmada. Acesso bloqueado nesta sessao; tente R novamente antes de sair.")
        finally:close_owned_candidate(c,root)
    print("Homologacao encerrada. Sistema principal preservado.")

if __name__=="__main__":
    try:main()
    except (EOFError,KeyboardInterrupt):print("Ensaio encerrado.")
    except Exception as exc:
        print("Ensaio interrompido:",type(exc).__name__)
        if os.environ.get("GITHUB_ACTIONS")=="true":
            import traceback
            traceback.print_exc()
        raise SystemExit(1)
