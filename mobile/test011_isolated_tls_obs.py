"""TLS -> disposable Kiara 4.2.1 -> isolated OBS. CI only, never production.
Uses the original pinned TLS transport, one-time tickets, combined backend and
OBS coordinator. No LAN listener, external access, installation or APK change.
"""
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from emergency import EmergencyControl, EmergencyAdapter
from native_tls_lab import Lab, Simulation, PinnedClient, PREP, CONF
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator
from test054411_obs_wiring import ConfigurableOBS, WiringTests
from test054412_combined_session import CombinedBackend
from test054416_real_obs import GuardedOBS, prepare_isolated_obs, require_inactive, MANUAL, AUTO

ACTIONS = {
    "ativar_emergencia": ("/api/settings", {"key": "hold", "value": True}),
    "obs_automatico": ("/api/obs/auto", {}),
}

class FixtureAdapter:
    def __init__(self, fixture, coordinator):
        if type(fixture) is not LocalFixture or type(coordinator) is not ObsCoordinator or coordinator.s is not fixture.server:
            raise TypeError("isolated fixture required")
        self.fx = fixture
        self.backend = CombinedBackend(fixture, coordinator)
        self.binding = None
        self.stale = False

    @property
    def hold(self):
        with self.fx.store.lock:
            return self.fx.store.setting("hold") is True

    def capture(self):
        return self.backend.snapshot()[0]

    def activate(self):
        action, expected = self.binding
        pair, hold, _ = self.backend.snapshot()
        if pair != expected:
            self.stale = True
            return "incerto"
        if action == "ativar_emergencia" and hold:
            return "verificado" if EmergencyAdapter.observed(self.fx.state()) and self.capture() == expected else "incerto"
        self.backend.expected = expected
        path, data = ACTIONS[action]
        self.backend.apply(path, dict(data))
        return "verificado"

class FixtureControl(EmergencyControl):
    """The original ticket engine is authoritative; bind action and revision."""
    def __init__(self, server, adapter):
        super().__init__(adapter)
        self.server = server
        self.bindings = {}

    def clear(self):
        with self.lock:
            self.tickets.clear()
            self.bindings.clear()

    def handle(self, path, body, token):
        with self.server.lock:
            if not self.server.authorized(token):
                return 403, {"error": "acesso"}
            if not self.server.control_enabled:
                return 404, {"error": "controle desabilitado"}
            action = body.get("action")
            if not isinstance(action, str) or action not in ACTIONS:
                return 400, {"error": "acao"}
            if path == PREP and set(body) == {"action"}:
                binding = (action, self.adapter.capture())
                code, result = super().handle(path, {"action": "ativar_emergencia"}, token)
                self.bindings = {k: v for k, v in self.bindings.items() if k in self.tickets}
                if code == 200:
                    self.bindings[result["confirmation"]] = binding
                return code, result
            if path != CONF or set(body) != {"action", "confirmation"} or not isinstance(body["confirmation"], str):
                return 400, {"error": "confirmacao"}
            key = body["confirmation"]
            binding = self.bindings.get(key)
            if binding is None or binding[0] != action:
                return 409, {"error": "confirmacao invalida"}
            self.adapter.binding = binding
            self.adapter.stale = False
            try:
                code, result = super().handle(path, {"action": "ativar_emergencia", "confirmation": key}, token)
                if code == 503 and self.adapter.stale:
                    return 409, {"error": "revisao obsoleta"}
                return code, result
            finally:
                self.adapter.binding = None
                self.bindings = {k: v for k, v in self.bindings.items() if k in self.tickets}

class FixtureTLS(Lab):
    """Separate loopback-only harness. Original 0.11 LAN simulation unchanged."""
    def __init__(self, root, fixture, coordinator):
        if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("KIARA_OBS_ISOLATED_CI") != "1":
            raise RuntimeError("isolated CI only")
        adapter = FixtureAdapter(fixture, coordinator)
        super().__init__(root, Simulation())
        self.sim = adapter
        self.control_enabled = False
        self.control = FixtureControl(self, adapter)

    def set_control(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("boolean required")
        with self.lock:
            self.control.clear()
            self.control_enabled = enabled

    def revoke(self):
        with self.lock:
            self.set_control(False)
            super().revoke()

class TLSCases(unittest.TestCase):
    post = WiringTests.post
    def setUp(self):
        self.fx = LocalFixture()
        self.addCleanup(self.fx.close)
        self.obs = ConfigurableOBS()
        self.fx.server.obs = self.obs
        self.c = ObsCoordinator(self.fx)
        self.fx.server.obs_coordinator = self.c
        tmp = tempfile.TemporaryDirectory(prefix="kiara-tls-fixture-")
        self.addCleanup(tmp.cleanup)
        self.server = FixtureTLS(Path(tmp.name), self.fx, self.c)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        def close():
            self.server.shutdown()
            self.server.server_close()
            thread.join(3)
        self.addCleanup(close)
        self.client = PinnedClient(self.server.server_port, self.server.fingerprint)
        code, reply = self.client.call("/ensaio/parear", {"pairing": self.server.pairing})
        self.assertEqual(code, 200)
        self.token = reply["token"]
        self.adapter = self.server.sim

    def call(self, path, body=None):
        return self.client.call(path, body, self.token)

    def prepare(self, action="ativar_emergencia"):
        code, reply = self.call(PREP, {"action": action})
        self.assertEqual(code, 200, reply)
        self.assertEqual(reply["expires_in"], 30)
        return {"action": action, "confirmation": reply["confirmation"]}

    def worker(self):
        t = threading.Thread(target=self.fx.server._sync_scenes, daemon=True)
        t.start()
        def close():
            self.fx.server.stop_event.set()
            t.join(8)
            self.assertFalse(t.is_alive())
        self.addCleanup(close)

    def test_default_gate_and_revocation(self):
        self.assertEqual(self.call(PREP, {"action": "ativar_emergencia"})[0], 404)
        self.assertEqual(self.client.call("/ensaio/estado")[0], 403)
        self.server.set_control(True)
        p = self.prepare()
        self.server.set_control(False)
        self.server.set_control(True)
        self.assertEqual(self.call(CONF, p)[0], 409)
        p = self.prepare()
        self.server.revoke()
        self.assertEqual(self.call(CONF, p)[0], 403)
        self.assertEqual(self.adapter.backend.calls, 0)
        self.assertFalse(self.adapter.hold)

    def test_emergency_observed_and_replay(self):
        self.server.set_control(True)
        p = self.prepare()
        self.assertEqual(self.call(CONF, p), (200, {"status": "verificado"}))
        self.assertTrue(EmergencyAdapter.observed(self.fx.state()))
        self.assertEqual(self.call("/ensaio/estado"), (200, {"simulation": True, "hold": True}))
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertEqual(self.call(CONF, self.prepare())[0], 200)
        self.assertEqual(self.adapter.backend.calls, 1)

    def test_action_binding(self):
        self.server.set_control(True)
        p = self.prepare()
        self.assertEqual(self.call(CONF, {**p, "action": "obs_automatico"})[0], 409)
        self.assertEqual(self.adapter.backend.calls, 0)
        self.assertEqual(self.call(CONF, p)[0], 200)

    def test_local_change_invalidates_ticket(self):
        self.server.set_control(True)
        p = self.prepare()
        self.fx.store.set_setting("publishing", not self.fx.store.setting("publishing"))
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertFalse(self.adapter.hold)
        self.assertEqual(self.adapter.backend.calls, 0)

    def test_uncertain_after_admission_never_replayed(self):
        self.server.set_control(True)
        p = self.prepare()
        self.adapter.backend.before_apply = lambda: self.fx.store.set_setting("publishing", not self.fx.store.setting("publishing"))
        self.assertEqual(self.call(CONF, p), (503, {"status": "incerto"}))
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertFalse(self.adapter.hold)
        self.assertEqual(self.adapter.backend.calls, 1)

    def test_manual_priority_and_resume(self):
        self.server.set_control(True)
        self.assertEqual(self.post("scene", {"name": "Manual"})[0], 200)
        self.worker()
        self.assertEqual(self.call(CONF, self.prepare())[0], 200)
        time.sleep(2.2)
        self.assertEqual(self.obs.scene_name, "Manual")
        self.assertEqual(self.fx.server.obs_manual_scene, "Manual")
        p = self.prepare("obs_automatico")
        self.assertEqual(self.call(CONF, p)[0], 200)
        self.assertEqual(self.obs.scene_name, "Auto")
        self.assertEqual(self.call(CONF, p)[0], 409)
        p = self.prepare("obs_automatico")
        self.assertEqual(self.post("scene", {"name": "Outra"})[0], 200)
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertEqual(self.obs.scene_name, "Outra")

    def test_false_ack_is_uncertain(self):
        self.server.set_control(True)
        self.fx.store.set_setting("hold", True)
        self.assertEqual(self.post("scene", {"name": "Manual"})[0], 200)
        self.obs.ignore = True
        self.worker()
        p = self.prepare("obs_automatico")
        self.assertEqual(self.call(CONF, p), (503, {"status": "incerto"}))
        self.assertEqual(self.call(CONF, p)[0], 409)
        self.assertEqual(self.obs.scene_name, "Manual")
        self.assertEqual(self.adapter.backend.calls, 1)

    def test_real_obs_tls(self):
        raw = prepare_isolated_obs()
        self.fx.server.obs = GuardedOBS()
        self.server.set_control(True)
        self.assertEqual(self.post("scene", {"name": MANUAL})[0], 200)
        self.worker()
        self.assertEqual(self.call(CONF, self.prepare())[0], 200)
        self.assertTrue(EmergencyAdapter.observed(self.fx.state()))
        time.sleep(2.2)
        self.assertEqual(raw.request("GetSceneList")["currentProgramSceneName"], MANUAL)
        p = self.prepare("obs_automatico")
        self.assertEqual(self.call(CONF, p)[0], 200)
        self.assertEqual(raw.request("GetSceneList")["currentProgramSceneName"], AUTO)
        self.assertEqual(self.call(CONF, p)[0], 409)
        ws = raw._connect()
        try:
            require_inactive(raw, ws)
        finally:
            raw._close(ws)
        print("PASS: TLS -> Kiara 4.2.1 -> OBS real isolado; prioridade manual preservada, sem saidas ativas", flush=True)

if __name__ == "__main__":
    unittest.main(verbosity=2)
