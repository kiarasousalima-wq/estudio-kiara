"""Local OBS ownership and monotonic control revision.
No listener, credentials, storage migration or output start/stop methods.
Lock order: coordinator -> store -> OBS (no OBS IO while holding Store.lock).
"""
import threading

class ObsCoordinator:
    def __init__(self,server):
        self.s=server
        self.lock=threading.RLock()
        self.revision=0

    def snapshot(self):
        with self.lock:
            return self.revision,self.s.obs_manual_scene

    def invalidate(self):
        with self.lock:
            self.revision+=1

    def manual(self,name):
        if not isinstance(name,str) or not name.strip():
            return "rejected"
        with self.lock:
            self.revision+=1
            # Manual ownership takes priority even if confirmation fails.
            self.s.obs_manual_scene=name
            self.s.obs_sync_status={"status":"manual_pendente"}
            try:
                self.s.obs.scene(name)
                result=self.s.obs.status()
                if result.get("connected") is True and result.get("scene")==name:
                    self.s.obs_sync_status={"status":"manual","scene":name}
                    return "observed"
            except Exception:
                pass
            self.s.obs_sync_status={"status":"falha_manual"}
            return "uncertain"

    def resume(self,expected):
        with self.lock:
            if type(expected) is not int or expected!=self.revision:
                return "stale"
            self.revision+=1
            self.s.obs_manual_scene=None
            self.s.obs_sync_status={"status":"retomando"}
            return "pending"

    def step(self,expected,phase,name):
        with self.lock:
            if type(expected) is not int or expected!=self.revision or self.s.obs_manual_scene is not None:
                return "stale"
            if phase not in ("espera","resultados","encerrada","emergencia") or not isinstance(name,str) or not name.strip():
                return "rejected"
            try:
                status=self.s.obs.status()
                if status.get("connected") is not True:
                    raise RuntimeError("OBS desconectado")
                if status.get("scene")!=name:
                    self.s.obs.scene(name)
                    status=self.s.obs.status()
                if status.get("connected") is not True or status.get("scene")!=name:
                    raise RuntimeError("Cena nao confirmada")
                self.s.obs_sync_status={"status":"ok","phase":phase,"scene":name}
                return "observed"
            except Exception:
                self.s.obs_sync_status={"status":"falha","phase":phase}
                return "uncertain"
