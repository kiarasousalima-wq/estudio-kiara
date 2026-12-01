"""Windows-only LAN homologation, isolated desktop and owned portable OBS.
No production paths, tokens, Tailscale, router or firewall modifications.
"""
import os
import socket
import tempfile
import threading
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

def main():
    if os.name!="nt":raise RuntimeError("Windows necessario")
    print("KIARA MOBILE 0.12 - HOMOLOGACAO ISOLADA")
    print("Nao execute durante a live. Somente cenas vazias do OBS portatil serao alteradas.")
    if input("Iniciar ensaio separado? [S/N] ").strip().upper()!="S":return
    host=private_host()
    state=Path(os.environ["LOCALAPPDATA"])/"Kiara"/"Mobile012Homologacao"
    state.mkdir(parents=True,exist_ok=True)
    cached=state/ARCHIVE
    with tempfile.TemporaryDirectory(prefix="kiara-mobile012-") as tmp:
        root=Path(tmp)
        if not cached.exists():
            archive=archive_path(root)
            # Persist verified download, never an unverified or partial file.
            import shutil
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
                    elif action=="M":print("Cena manual:",c.coordinator.manual(MANUAL))
                    elif action=="R" and input("Digite REVOGAR: ").strip()=="REVOGAR":
                        try:s.revoke();print("Autorizacao revogada.")
                        except OSError:print("Revogacao persistente nao confirmada. Acesso bloqueado nesta sessao; tente R novamente antes de sair.")
        finally:c.close()
    print("Homologacao encerrada. Sistema principal preservado.")

if __name__=="__main__":
    try:main()
    except (EOFError,KeyboardInterrupt):print("Ensaio encerrado.")
    except Exception as exc:
        print("Ensaio interrompido:",type(exc).__name__)
        raise SystemExit(1)
