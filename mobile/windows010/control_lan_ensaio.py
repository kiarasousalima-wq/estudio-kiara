"""Opt-in simulation only. No production backend, desktop access or OBS."""
from guarded_lan import GuardedLanLab
from pairing_lan import LanHandler, Simulation
from native_tls_lab import Handler, PREP, CONF
from emergency import EmergencyControl

class GatedEmergencyControl(EmergencyControl):
    def __init__(self,server):
        self.server=server
        super().__init__(server.sim)
    def handle(self,path,body,token):
        # Handler has already read bounded JSON and authenticated the caller.
        # Local gate and authorization use the same server lock.
        with self.server.lock:
            if not self.server.authorized(token):return 403,{'error':'acesso'}
            if type(self.server.sim) is not Simulation or not self.server.control_enabled:
                return 404,{'error':'controle desabilitado'}
            return super().handle(path,body,token)

class ControlLanHandler(LanHandler):
    def do_POST(self):
        if self.path in (PREP,CONF) and type(self.server) is ControlLanLab:
            return Handler.do_POST(self)
        return super().do_POST()

class ControlLanLab(GuardedLanLab):
    def __init__(self,root,simulation,host,*,protector=None):
        super().__init__(root,simulation,host,protector=protector)
        self.control_enabled=False
        self.control=GatedEmergencyControl(self)
        self.RequestHandlerClass=ControlLanHandler
    def set_control(self,enabled):
        if type(enabled) is not bool:raise ValueError('boolean required')
        with self.lock:
            with self.control.lock:self.control.tickets.clear()
            self.control_enabled=enabled
    def revoke(self):
        with self.lock:
            self.set_control(False)
            super().revoke()
