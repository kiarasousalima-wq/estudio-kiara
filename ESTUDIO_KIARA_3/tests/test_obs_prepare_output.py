import copy
import json
import tempfile
import unittest
from pathlib import Path
from kiara3.obs_setup import local_settings, prepare, same_output, SCENE, SOURCE

class Fixture:
    def __init__(self):
        self.scenes={"Cena":[]}
        self.inputs={}
        self.transforms={}
        self.muted={}
        self.volume={}
        self.calls=[]
        self.live=False
        self.record=False
        self.bad_read=False
    def call(self,name,data=None):
        data=data or {}
        if name.startswith(("Set","Create","Remove","Start","Stop")): self.calls.append(name)
        if name=="GetStreamStatus": return {"outputActive":self.live}
        if name=="GetRecordStatus": return {"outputActive":self.record}
        if name=="GetVersion": return {"availableRequests":[]}
        if name=="GetSceneList": return {"scenes":[{"sceneName":s} for s in self.scenes],"currentProgramSceneName":"Cena"}
        if name=="GetInputList": return {"inputs":[{"inputName":i,"inputKind":v["inputKind"]} for i,v in self.inputs.items()]}
        if name=="GetInputSettings": return copy.deepcopy(self.inputs[data["inputName"]])
        if name=="GetSceneItemList": return {"sceneItems":copy.deepcopy(self.scenes[data["sceneName"]])}
        if name=="GetVideoSettings": return {"baseWidth":1280,"baseHeight":720}
        if name=="CreateScene": self.scenes[data["sceneName"]]=[];return {}
        if name=="CreateInput":
            source=data["inputName"];self.inputs[source]={"inputKind":data["inputKind"],"inputSettings":copy.deepcopy(data["inputSettings"])}
            self.scenes[data["sceneName"]].append({"sceneItemId":1,"sceneItemEnabled":True,"sourceName":source})
            self.muted[source]=False;self.volume[source]=.6;return {"sceneItemId":1}
        if name=="SetInputSettings": self.inputs[data["inputName"]]["inputSettings"].update(data["inputSettings"]);return {}
        if name=="SetInputMute": self.muted[data["inputName"]]=data["inputMuted"];return {}
        if name=="SetInputVolume": self.volume[data["inputName"]]=data["inputVolumeMul"];return {}
        if name=="SetSceneItemTransform": self.transforms[data["sceneName"]]=copy.deepcopy(data["sceneItemTransform"]);return {}
        if name=="SetSceneItemEnabled": self.scenes[data["sceneName"]][0]["sceneItemEnabled"]=data["sceneItemEnabled"];return {}
        if name=="GetSceneItemTransform":
            t=copy.deepcopy(self.transforms[data["sceneName"]])
            if self.bad_read:t["positionX"]=10
            return {"sceneItemTransform":t}
        if name=="GetInputMute": return {"inputMuted":self.muted[data["inputName"]]}
        if name=="GetInputVolume": return {"inputVolumeMul":self.volume[data["inputName"]]}
        raise AssertionError(name)

class SetupTests(unittest.TestCase):
    def test_create_and_idempotent(self):
        f=Fixture();r=prepare(f.call,8790);self.assertTrue(r["verified"]);self.assertEqual((r["scene"],r["source"]),(SCENE,SOURCE));self.assertTrue(r["muted"]);self.assertEqual(f.scenes["Cena"],[])
        self.assertEqual(f.transforms[SCENE]["boundsWidth"],1280)
        before=f.calls.count("CreateInput");r=prepare(f.call,8790);self.assertFalse(r["created"]);self.assertEqual(f.calls.count("CreateInput"),before)
        self.assertFalse(any(x.startswith(("Start","Stop","Remove")) for x in f.calls))
    def test_reuse_existing(self):
        f=Fixture();f.call("CreateInput",{"sceneName":"Cena","inputName":"Navegador","inputKind":"browser_source","inputSettings":{"url":"http://localhost:8790/live?v=4.2.1"}})
        f.calls.clear();r=prepare(f.call,8790);self.assertEqual(r["scene"],"Cena");self.assertEqual(r["source"],"Navegador");self.assertFalse(r["muted"]);self.assertEqual(r["volume"],.6);self.assertNotIn("CreateScene",f.calls)
    def test_record_and_live_block(self):
        for key in ("record","live"):
            f=Fixture();setattr(f,key,True)
            with self.assertRaises(ValueError):prepare(f.call,8790)
            self.assertEqual(f.calls,[])
    def test_duplicate_block(self):
        f=Fixture();f.inputs={n:{"inputKind":"browser_source","inputSettings":{"url":"http://127.0.0.1:8790/live"}} for n in ("a","b")}
        with self.assertRaises(ValueError):prepare(f.call,8790)
        self.assertEqual(f.calls,[])
    def test_unconfirmed_transform(self):
        f=Fixture();f.bad_read=True
        with self.assertRaises(RuntimeError):prepare(f.call,8790)
    def test_preserve_group(self):
        f=Fixture();f.scenes["Cena"]=[{"sourceName":"Grupo","isGroup":True}]
        with self.assertRaises(ValueError):prepare(f.call,8790)
        self.assertEqual(f.calls,[])
    def test_local_config(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"obs-studio/plugin_config/obs-websocket/config.json";p.parent.mkdir(parents=True)
            fixture={"server_enabled":True,"auth_required":True,"server_port":4455,"server_password":"fixture-only"}
            p.write_text(json.dumps(fixture),encoding="utf-8")
            self.assertEqual(local_settings(d),{"host":"127.0.0.1","port":4455,"password":"fixture-only"})
            fixture["auth_required"]=False;p.write_text(json.dumps(fixture),encoding="utf-8")
            with self.assertRaises(ValueError):local_settings(d)
    def test_url(self):
        self.assertTrue(same_output("http://127.0.0.1:8790/live?v=4.2.1",8790))
        self.assertFalse(same_output("http://127.0.0.1:18790/live",8790))
        self.assertFalse(same_output("https://example.com:8790/live",8790))

    def test_preview_not_repurposed(self):
        f=Fixture()
        f.call("CreateInput",{"sceneName":"Cena","inputName":"Previa","inputKind":"browser_source","inputSettings":{"url":"http://127.0.0.1:8790/live?preview=1"}})
        f.calls.clear()
        with self.assertRaises(ValueError):prepare(f.call,8790)
        self.assertEqual(f.calls,[])

    def test_migrate_previous_port_on_v13(self):
        f=Fixture()
        f.call("CreateInput",{"sceneName":"Cena","inputName":"Navegador","inputKind":"browser_source","inputSettings":{"url":"http://127.0.0.1:8790/live?v=4.2.1"}})
        f.calls.clear()
        r=prepare(f.call,8813)
        self.assertEqual(r["scene"],"Cena")
        self.assertEqual(r["url"],"http://127.0.0.1:8813/live")
        self.assertNotIn("CreateScene",f.calls)
        self.assertNotIn("CreateInput",f.calls)
