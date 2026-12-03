import tempfile
import unittest
from pathlib import Path

from kiara3.mobile_control import CONF, PREP, NativeBackend, NativeControl
from kiara3.obs_four import SCENES, SOURCE
from kiara3.server import KiaraServer
from kiara3.storage import Store

WAIT, RESULTS, END, AUTO = (
    "tela_aguardando", "tela_resultados", "tela_encerramento", "tela_programacao"
)

class MobileScreenTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Store(Path(directory) / "private.sqlite")
        self.addCleanup(self.store.close)
        self.server = KiaraServer(("127.0.0.1", 0), self.store, {"sources": []})
        self.addCleanup(self.server.server_close)
        self.server.release_identity = {"kind": "test"}
        self.store.set_setting("hold", False)
        self.store.set_setting("publishing", False)
        obs = self.server.obs
        obs._enabled = True
        obs.config["scene_map"] = dict(SCENES)
        self.server.obs_auto.set_state("conectado", "Fixture", "pronta")
        self.current = SCENES["espera"]
        self.accept = self.source = True
        self.on_switch = None
        self.switches = []
        obs._connect = object
        obs._close = lambda ws: None
        obs._exchange = self.exchange
        obs.scene = self.switch
        obs.status = lambda: {"connected": obs._enabled, "scene": self.current, "streaming": False}
        self.backend = NativeBackend(self.server)
        self.token = "z"*43
        self.control = NativeControl(self.backend, lambda t: t == self.token)
        self.control.set_control(True)

    def exchange(self, ws, name, data=None):
        if name == "GetSceneList":
            return {"scenes": [{"sceneName": s} for s in SCENES.values()]}
        if name == "GetInputSettings":
            return {"inputKind": "browser_source", "inputSettings": {"url": f"http://127.0.0.1:{self.server.server_port}/live", "width": 1920, "height": 1080, "is_local_file": False, "reroute_audio": True}}
        if name == "GetVideoSettings":
            return {"baseWidth": 1920, "baseHeight": 1080}
        if name == "GetSceneItemList":
            return {"sceneItems": [{"sourceName": SOURCE, "sceneItemId": 1, "sceneItemEnabled": self.source}]}
        if name == "GetSceneItemTransform":
            return {"sceneItemTransform": {"boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth":1920, "boundsHeight":1080, **dict.fromkeys(("positionX","positionY","rotation","cropLeft","cropRight","cropTop","cropBottom"),0)}}
        raise AssertionError(name)

    def switch(self, target):
        self.switches.append(target)
        if self.accept:
            self.current = target
        if self.on_switch:
            self.on_switch()

    def prepare(self, action):
        code, data = self.control.handle(PREP, {"action": action}, self.token)
        self.assertEqual(code, 200, data)
        return {"action": action, "confirmation": data["confirmation"]}

    def done(self, ticket):
        return self.control.handle(CONF, ticket, self.token)

    def test_selects_physical_and_presentation_scene_then_returns_to_schedule(self):
        self.assertTrue({WAIT, RESULTS, END, AUTO} <= set(self.backend.actions()))
        self.server.obs_manual_scene = "Outra cena"
        for action, phase, mode in ((WAIT,"espera","waiting"), (RESULTS,"resultados","results"), (END,"encerrada","closed"), (AUTO,"espera","auto")):
            ticket = self.prepare(action)
            self.assertEqual(self.done(ticket)[0], 200)
            self.assertEqual((self.current, self.store.screen_mode()), (SCENES[phase], mode))
            self.assertIsNone(self.server.obs_manual_scene)
            self.assertEqual(self.done(ticket)[0], 409)
        self.assertFalse(self.store.setting("publishing"))
        self.assertEqual(self.store.events(), [])

    def test_emergency_after_prepare_invalidates_ticket_without_scene_io(self):
        ticket = self.prepare(RESULTS)
        self.store.set_setting("hold", True)
        self.assertEqual(self.done(ticket)[0], 409)
        self.assertNotIn(RESULTS, self.backend.actions())
        self.assertNotEqual(self.control.handle(PREP, {"action": RESULTS}, self.token)[0], 200)
        self.assertTrue(self.store.setting("hold"))
        self.assertEqual(self.switches, [])

    def test_removed_source_or_failed_readback_does_not_commit_mode(self):
        self.store.set_screen_mode("waiting")
        self.source = False
        self.assertEqual(self.done(self.prepare(END))[0], 503)
        self.assertEqual((self.switches, self.store.screen_mode()), ([], "waiting"))
        self.source = True
        self.accept = False
        self.assertEqual(self.done(self.prepare(END))[0], 503)
        self.assertEqual(self.store.screen_mode(), "waiting")
        self.assertEqual(self.switches, [SCENES["encerrada"]])
        self.assertFalse(self.store.setting("publishing"))

    def test_legacy_disconnected_or_unauthorized_denies_without_switch(self):
        self.assertEqual(self.control.handle(PREP, {"action": RESULTS}, "x"*43)[0], 403)
        self.server.release_identity = None
        self.assertNotIn(RESULTS, self.backend.actions())
        self.assertNotEqual(self.control.handle(PREP, {"action": RESULTS}, self.token)[0], 200)
        self.server.release_identity = {"kind": "test"}
        self.server.obs._enabled = False
        self.assertNotEqual(self.control.handle(PREP, {"action": RESULTS}, self.token)[0], 200)
        self.assertEqual(self.switches, [])

    def test_pc_override_during_scene_command_does_not_get_overwritten(self):
        self.on_switch = lambda: self.store.set_screen_mode("waiting")
        self.assertEqual(self.done(self.prepare(END))[0], 409)
        self.assertEqual(self.store.screen_mode(), "waiting")
