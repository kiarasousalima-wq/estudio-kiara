"""Local automatic connection; no secret output, no stream start/stop."""
import threading
from .obs_setup import local_settings, idle, prepare
from .obs_launcher import open_obs

class AutoOBS:
    def __init__(self, server, settings=local_settings, launcher=open_obs):
        self.s=server
        self.settings=settings
        self.launcher=launcher
        self.state={"phase":"procurando","detail":"Procurando OBS local.","source":"pendente"}
        self.started=False
        self.launch_attempted=False
        self.prepare_attempted=False
        self.thread=None

    def snapshot(self):
        return dict(self.state)

    def set_state(self,phase,detail,source=None):
        self.state={"phase":phase,"detail":detail,
                    "source":self.state["source"] if source is None else source}

    def start(self):
        if self.started:
            return
        self.started=True
        self.thread=threading.Thread(target=self.run,daemon=True,name="kiara-obs-auto")
        self.thread.start()

    def run(self):
        while not self.s.stop_event.is_set():
            try:
                self.tick()
            except Exception:
                self.set_state("aguardando","OBS ainda indisponível; nova tentativa automática.")
            self.s.stop_event.wait(6 if self.state["phase"]=="conectado" else 12)

    def tick(self):
        obs=self.s.obs
        c=self.s.obs_coordinator
        should_launch=False
        with c.lock,obs._lock:
            if not obs._enabled:
                self.set_state("pausado","Conexão automática pausada pelo operador.")
                return
            result=obs.status()
            if not result.get("connected"):
                previous=obs.config.copy()
                password=obs._password
                try:
                    result=obs.connect(self.settings())
                except Exception:
                    obs.configure({**previous,"password":password})
                    self.set_state("aguardando","Aguardando OBS e sua configuração WebSocket local.")
                    if not self.launch_attempted:
                        self.launch_attempted=True
                        should_launch=True
                else:
                    c.invalidate()
                    self.set_state("conectado","Conexão WebSocket autenticada.")
            if result.get("connected"):
                self.launch_attempted=True
                self.set_state("conectado","Conexão WebSocket confirmada.")
                if self.state["source"]=="pronta":
                    self.set_state("conectado","OBS conectado; fonte Kiara preparada.","pronta")
                elif c.snapshot()[1] is not None or any(obs.config["scene_map"].values()):
                    self.set_state("conectado","Conexão confirmada; configuração de cenas preservada.","preservada")
                elif not self.prepare_attempted:
                    try:
                        idle(obs.request)
                    except Exception:
                        self.set_state("conectado","Conexão confirmada. Preparação aguarda OBS fora de transmissão/gravação.","aguardando")
                    else:
                        self.prepare_attempted=True
                        ws=None
                        try:
                            ws=obs._connect()
                            request=lambda name,data=None:obs._exchange(ws,name,data)
                            out=prepare(request,self.s.server_port)
                            idle(request)
                        except Exception:
                            self.set_state("conectado","OBS conectado. Fonte requer revisão local; não serão repetidas edições automaticamente.","revisar")
                        finally:
                            obs._close(ws)
                        if self.state["source"]!="revisar":
                            try:
                                idle(obs.request)
                                name=out["scene"]
                                if c.manual(name)!="observed":
                                    raise RuntimeError()
                                obs.configure({"scene_map":dict.fromkeys(("espera","resultados","emergencia","encerrada"),name)})
                                c.resume(c.revision)
                                self.set_state("conectado","OBS conectado; cena e fonte Kiara verificadas. Pausa/publicação preservadas.","pronta")
                            except Exception:
                                self.set_state("conectado","OBS conectado; confirme a seleção da cena no painel.","revisar")
                elif self.state["source"]=="revisar":
                    self.set_state("conectado","OBS conectado. Fonte requer revisão local.","revisar")
        if should_launch and not self.s.stop_event.is_set():
            try:
                result=self.launcher()
                if result=="nao_encontrado":
                    self.set_state("aguardando","OBS não localizado. Instale/abra OBS Studio neste Windows.")
                elif result in ("iniciado","ja_aberto"):
                    self.set_state("aguardando","OBS aberto. Aguardando autenticação WebSocket.")
            except Exception:
                pass
