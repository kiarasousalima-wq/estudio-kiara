"""Local-only administration of the optional mobile listener.

Uses the existing panel token and loopback HTTP server. The listener is never
started by reading status or opening the panel.
"""
import socket
import threading
from pathlib import Path

def route_host():
    # UDP connect selects the existing route; no packet is sent.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1",9))
        return sock.getsockname()[0]

class MobileAdmin:
    def __init__(self,server,root):
        self.server=server
        self.root=Path(root)
        self.lock=threading.RLock()
        self.service=None
        self.closed=False
    def status(self):
        with self.lock:
            if self.service is None:
                return {"active":False,"paired":False,"enabled":False,"fault":False}
            s=self.service.lan
            with s.lock:
                return {"active":True,"paired":s.digest is not None,
                        "enabled":s.control.enabled,"fault":s.revocation_fault}
    def start(self,host=None):
        with self.lock:
            if self.closed:raise RuntimeError("Servidor encerrando.")
            if self.service is None:
                from .mobile_lan import MobileService
                self.service=MobileService(self.server,host or route_host(),self.root)
            return self.status()
    def dispatch(self,action,data):
        with self.lock:
            if self.closed:raise RuntimeError("Servidor encerrando.")
            if type(data) is not dict:raise ValueError("Solicitação inválida.")
            if action=="status" and not data:return self.status()
            if action=="start" and not data:return self.start()
            if self.service is None:raise ValueError("Inicie a conexão Mobile primeiro.")
            s=self.service.lan
            if action=="pair" and not data:
                return {**self.status(),"pairing":s.new_payload()}
            if action=="enable" and data=={"confirm":"OPERACAO REAL"}:
                s.set_control(True)
            elif action=="disable" and not data:
                s.set_control(False)
            elif action=="revoke" and data=={"confirm":"REVOGAR"}:
                s.revoke()
            elif action=="stop" and not data:
                self.service.close();self.service=None
            else:raise ValueError("Ação ou confirmação inválida.")
            return self.status()
    def close(self):
        with self.lock:
            self.closed=True
            if self.service is not None:
                self.service.close();self.service=None
