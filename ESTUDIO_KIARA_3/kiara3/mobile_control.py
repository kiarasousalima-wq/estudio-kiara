"""Native command contract. No network listener or production activation.
Only an authenticated transport may invoke this contract. Local gate is off by
default; one short-lived ticket per actor. No admin token leaves the server.
"""
from contextlib import nullcontext
import hashlib
import hmac
import re
import secrets
import threading
import time
from datetime import datetime
from .core import TZ,presentation,on_air
from . import __version__

SCREEN_ACTIONS={
    "tela_aguardando": "waiting", "tela_resultados": "results",
    "tela_encerramento": "closed", "tela_programacao": "auto",
}
SCREEN_PHASES={"waiting":"espera","results":"resultados","closed":"encerrada"}
ACTIONS=frozenset(("ativar_emergencia","desativar_emergencia","obs_automatico","abrir_obs","conectar_obs",*SCREEN_ACTIONS))
PREP="/api/controle/preparar"
CONF="/api/controle/confirmar"

class NativeBackend:
    def __init__(self,server):
        if __version__!="4.2.1" or not hasattr(server,"obs_coordinator"):
            raise ValueError("incompatible server")
        self.s=server
        self.c=server.obs_coordinator
        self.store=server.store

    def revision(self):
        return self.s.control_revision()

    @property
    def hold(self):
        return self.store.setting("hold") is True

    def presentation(self):
        with self.store.lock:
            now=datetime.now(TZ)
            p=presentation(self.store.events(limit=None),now,self.store.setting("publishing"),self.hold)
            air=on_air(p,now,self.store.focus_game())
            mode=self.store.screen_mode()
        phase="emergencia" if p["phase"]=="emergencia" else (
            {"closed":"encerrada","waiting":"espera","results":"resultados"}.get(mode,p["phase"]))
        return p,air,phase

    def managed_four(self):
        from .obs_four import SCENES
        return bool(getattr(self.s,"release_identity",None)) and self.s.obs.config.get("scene_map")==SCENES

    def actions(self):
        actions=["ativar_emergencia","obs_automatico","abrir_obs","conectar_obs"]
        if self.managed_four() and self.s.obs._enabled:
            actions.append("desativar_emergencia")
            if not self.hold:
                actions.extend(SCREEN_ACTIONS)
        return actions

    def select_screen(self, mode, expected):
        """Called under the OBS coordinator lock; never disables the safety gate."""
        from .obs_four import SCENES,verify_server
        if self.hold or not self.managed_four() or not self.s.obs._enabled:
            return "rejected"
        try:
            verify_server(self.s)
        except Exception:
            return "incerto"
        with self.store.lock:
            if self.revision()!=expected:
                return "stale"
            phase=SCREEN_PHASES.get(mode)
            if phase is None:
                phase=presentation(self.store.events(limit=None),datetime.now(TZ),
                                    self.store.setting("publishing"),False)["phase"]
            if phase not in SCENES or phase=="emergencia":
                return "incerto"
        old_manual=self.s.obs_manual_scene
        if self.c.resume(expected[1])!="pending":
            return "stale"
        new_revision=(expected[0],self.c.revision)
        observed=self.c.step(self.c.revision,phase,SCENES[phase])=="observed"
        stale=False
        committed=False
        try:
            with self.store.lock:
                stale=self.hold or self.revision()!=new_revision
                if observed and not stale:
                    self.store.set_screen_mode(mode)
                    committed=True
                    return "verificado"
        finally:
            if not committed:
                self.c.invalidate()
                self.s.obs_manual_scene=old_manual
                self.s.obs_sync_status={"status":"incerto"}
        return "stale" if stale else "incerto"

    def emergency_observed(self):
        p,a,_=self.presentation()
        return (self.hold and p.get("phase")=="emergencia" and p.get("events")==[]
                and "next" in p and p["next"] is None and a.get("events")==[]
                and "game" in a and a["game"] is None)

    def obs_mode(self):
        with self.c.lock:
            revision=self.revision()
            manual=self.s.obs_manual_scene
            _,_,phase=self.presentation()
            expected=self.s.obs.config.get("scene_map",{}).get(phase)
            status=self.s.obs.status()
            if self.revision()!=revision or status.get("connected") is not True:return "incerto"
            if self.managed_four() and self.s.obs_auto.snapshot()["source"]!="pronta":return "incerto"
            if manual is not None:
                return "manual" if status.get("scene")==manual else "incerto"
            _,_,after_phase=self.presentation()
            sync=self.s.obs_sync_status
            if (phase==after_phase and expected and status.get("scene")==expected
                and sync.get("status")=="ok" and sync.get("scene")==expected and sync.get("phase")==phase):
                return "automatico"
            return "incerto"

    def apply(self,action,expected):
        if action=="abrir_obs":
            if self.revision()!=expected:return "stale"
            from .obs_launcher import open_obs
            return open_obs()
        if action=="conectar_obs":
            # Opening the OBS process and connecting Kiara to OBS WebSocket are
            # separate observable operations. Never start streaming here.
            with self.c.lock:
                if self.revision()!=expected:return "stale"
                obs=self.s.obs
                # An explicit, authorized mobile reconnect may resume a local
                # connection that was manually disconnected. The session password
                # is cleared on disconnect; try the R2 local settings immediately
                # rather than returning a false failure until the next auto tick.
                auto=getattr(self.s,"obs_auto",None)
                with (obs._lock if auto is not None else nullcontext()):
                    previous=obs.config.copy() if auto is not None else None
                    password=obs._password if auto is not None else None
                    try:
                        status=obs.connect()
                    except RuntimeError as first:
                        error=first
                        if auto is not None:
                            try:
                                settings=auto.settings()
                            except (ValueError,OSError):
                                settings=None
                            if settings is not None:
                                try:
                                    status=obs.connect(settings)
                                except (RuntimeError,ValueError) as retry:
                                    error=retry
                                    obs.configure({**previous,"password":password})
                                else:
                                    error=None
                        if error is not None:
                            message=str(error)
                            if "Informe a senha" in message or "recusou a senha" in message:
                                return "senha_necessaria"
                            if "habilite o servidor WebSocket" in message or "tempo de resposta" in message:
                                return "websocket_indisponivel"
                            return "falha_conexao"
                return "conectado" if status.get("connected") is True else "falha_conexao"
        with self.c.lock:
            if self.revision()!=expected:return "stale"
            if action in SCREEN_ACTIONS:
                return self.select_screen(SCREEN_ACTIONS[action],expected)
            if action=="ativar_emergencia":
                with self.store.lock:
                    if self.revision()!=expected:return "stale"
                    if not self.hold:
                        self.store.set_setting("hold",True)
                        self.store.sync_publications()
                if self.managed_four():
                    from .obs_four import SCENES,verify_server
                    if not self.s.obs._enabled:return "incerto"
                    try:verify_server(self.s)
                    except Exception:return "incerto"
                    self.c.resume(self.c.revision)
                    result=self.c.step(self.c.revision,"emergencia",SCENES["emergencia"])
                    if result!="observed":return "incerto"
                return "verificado" if self.emergency_observed() else "incerto"
            if action=="desativar_emergencia":
                if not self.managed_four() or not self.s.obs._enabled:return "rejected"
                from .obs_four import SCENES,verify_server
                try:verify_server(self.s)
                except Exception:return "incerto"
                with self.store.lock:
                    if self.revision()!=expected:return "stale"
                    # Choose the normal target without releasing the safety gate.
                    p=presentation(self.store.events(limit=None),datetime.now(TZ),
                        self.store.setting("publishing"),False)
                    phase={"closed":"encerrada","waiting":"espera","results":"resultados"}.get(self.store.screen_mode(),p["phase"])
                self.c.resume(self.c.revision)
                if self.c.step(self.c.revision,phase,SCENES[phase])!="observed":
                    return "incerto"
                with self.store.lock:
                    if self.hold:
                        self.store.set_setting("hold",False)
                        self.store.sync_publications()
                return "verificado" if not self.hold else "incerto"
            if action!="obs_automatico":return "rejected"
            if not self.s.obs._enabled:return "incerto"
            if self.managed_four():
                from .obs_four import verify_server
                try:verify_server(self.s)
                except Exception:return "incerto"
            mode=self.obs_mode()
            if mode=="automatico":return "verificado" if self.revision()==expected else "stale"
            old=self.s.obs_manual_scene
            if not self.managed_four() and (old is None or mode!="manual"):
                return "incerto"
            _,_,phase=self.presentation()
            name=self.s.obs.config.get("scene_map",{}).get(phase)
            if not name or self.revision()!=expected:return "incerto"
            if self.c.resume(expected[1])!="pending":return "stale"
            try:
                if (self.c.step(self.c.revision,phase,name)=="observed" and self.obs_mode()=="automatico"
                    and self.revision()==(expected[0],expected[1]+1)):
                    return "verificado"
            except Exception:
                pass
            # Do not send another scene command after an uncertain outcome.
            # Reassert manual ownership to block the automatic worker; do not
            # claim the old scene was restored, as the OBS outcome is unknown.
            self.c.invalidate()
            self.s.obs_manual_scene=old
            self.s.obs_sync_status={"status":"falha_manual"}
            return "incerto"

class NativeControl:
    def __init__(self,backend,authorized,clock=time.monotonic):
        self.backend=backend
        self.authorized=authorized
        self.clock=clock
        self.lock=threading.RLock()
        self.tickets={}
        self.enabled=False
    def set_control(self,enabled):
        if type(enabled) is not bool:raise ValueError("boolean required")
        with self.lock:
            self.enabled=enabled
            self.tickets.clear()
    def clear(self):
        with self.lock:self.tickets.clear()
    def handle(self,path,body,token):
        with self.lock:
            if not isinstance(token,str) or not re.fullmatch("[A-Za-z0-9_-]{43}",token) or not self.authorized(token):
                return 403,{"error":"acesso"}
            if not self.enabled:return 404,{"error":"controle desabilitado"}
            if type(body) is not dict or type(body.get("action")) is not str or body["action"] not in ACTIONS:
                return 400,{"error":"acao"}
            actor=hashlib.sha256(token.encode("ascii")).digest()
            action=body["action"];now=self.clock()
            self.tickets={k:v for k,v in self.tickets.items() if v[1]>now}
            if path==PREP and set(body)=={"action"}:
                if action in SCREEN_ACTIONS and action not in self.backend.actions():
                    return 409,{"error":"tela indisponivel"}
                self.tickets={k:v for k,v in self.tickets.items() if not hmac.compare_digest(v[0],actor)}
                if len(self.tickets)>=16:return 429,{"error":"limite"}
                key=secrets.token_urlsafe(24)
                self.tickets[key]=(actor,now+30,action,self.backend.revision())
                return 200,{"confirmation":key,"expires_in":30}
            if path!=CONF or set(body)!={"action","confirmation"} or not isinstance(body["confirmation"],str):
                return 400,{"error":"confirmacao"}
            key=body["confirmation"];ticket=self.tickets.get(key)
            if not ticket or not hmac.compare_digest(ticket[0],actor) or ticket[2]!=action:
                return 409,{"error":"confirmacao invalida"}
            del self.tickets[key]
            try:result=self.backend.apply(action,ticket[3])
            except Exception:result="incerto"
            if result=="stale":return 409,{"error":"revisao obsoleta"}
            if result=="verificado":return 200,{"status":"verificado"}
            if result in ("iniciado","ja_aberto","conectado"):
                return 200,{"status":"verificado","effect":result}
            if result in ("nao_encontrado","falha","senha_necessaria","websocket_indisponivel","falha_conexao"):
                return 503,{"status":"incerto","reason":result}
            return 503,{"status":"incerto"}
