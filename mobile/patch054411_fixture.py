"""Patch only the disposable original checkout used by CI.
No production installation or real OBS. Exact anchors required.
"""
from pathlib import Path
import sys

p=Path(sys.argv[1])
s=p.read_text(encoding="utf-8")
def replace(old,new):
    global s
    if s.count(old)!=1:
        raise RuntimeError("source anchor mismatch")
    s=s.replace(old,new)
start=s.index("    def _sync_scenes(self):")
end=s.index("\n    def ",start+10)
original=s[start:end]
assert 'self.stop_event.wait(2)' in original
s=s[:start]+'''    def _sync_scenes(self):
        last_phase = None
        last_check = float("-inf")
        last_revision = None
        c = self.obs_coordinator
        while not self.stop_event.is_set():
            with c.lock:
                revision, manual = c.snapshot()
                scene_map = dict(self.obs.config.get("scene_map", {}))
                if not self.obs._enabled:
                    last_phase = None
                    self.obs_sync_status = {"status": "desconectado"}
                elif manual is not None:
                    last_phase = None
                elif not any(scene_map.values()):
                    last_phase = None
                    self.obs_sync_status = {"status": "desativado"}
                else:
                    with self.store.lock:
                        events = self.store.events(limit=None)
                        now = datetime.now(TZ)
                        presented = presentation(events, now, self.store.setting("publishing"), self.store.setting("hold"))
                        screen_mode = self.store.screen_mode()
                    phase = "emergencia" if presented["phase"] == "emergencia" else (
                        "encerrada" if screen_mode == "closed" else "espera" if screen_mode == "waiting" else "resultados" if screen_mode == "results" else presented["phase"])
                    name = scene_map.get(phase)
                    if name and ((phase, name) != last_phase or revision != last_revision or time.monotonic() - last_check >= 10):
                        last_check = time.monotonic()
                        result = c.step(revision, phase, name)
                        last_phase = (phase, name) if result == "observed" else None
                        last_revision = revision
                    elif not name:
                        last_phase = None
                        self.obs_sync_status = {"status": "desativado"}
            self.stop_event.wait(2)
''' +s[end:]
old_start=s.index('            elif path in {"/api/obs/connect", "/api/obs/config"}:')
old_end=s.index('            elif path == "/api/sources/poll":',old_start)
assert 'self.server.obs.scene(name)' in s[old_start:old_end]
s=s[:old_start]+'''            elif path in {"/api/obs/connect", "/api/obs/config"}:
                c = self.server.obs_coordinator
                with c.lock:
                    c.revision += 1
                    self.server.obs_sync_status = {"status": "retomando"}
                    try:
                        safe_config = self.server.obs.configure(data)
                        updated = {**self.server.config, "obs": safe_config}
                        if self.server.config_path:
                            persist_config(self.server.config_path, updated)
                        self.server.config = updated
                        out = self.server.obs.connect() if path.endswith("/connect") else {"ok": True, "config": safe_config}
                    except Exception:
                        self.server.obs_sync_status = {"status": "falha"}
                        raise
            elif path == "/api/obs/disconnect":
                c = self.server.obs_coordinator
                with c.lock:
                    c.revision += 1
                    self.server.obs_manual_scene = None
                    self.server.obs_sync_status = {"status": "retomando"}
                    try:
                        out = self.server.obs.disconnect()
                        self.server.obs_sync_status = {"status": "desconectado"}
                    except Exception:
                        self.server.obs_sync_status = {"status": "falha"}
                        raise
            elif path == "/api/obs/scene":
                name = data.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Cena inválida")
                result = self.server.obs_coordinator.manual(name)
                if result != "observed":
                    return self._json(503, {"error": "Cena nao confirmada"})
                out = {"ok": True}
            elif path == "/api/obs/auto":
                c = self.server.obs_coordinator
                with c.lock:
                    result = c.resume(c.revision)
                    if result != "pending":
                        return self._json(409, {"error": "Revisao obsoleta"})
                out = {"ok": True}
''' +s[old_end:]
p.write_text(s,encoding="utf-8")
