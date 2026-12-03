"""OBS real disposable Windows CI; no operator installation or account.
Reuses the official verified portable OBS 30.0.2 fixture from the earlier project.
"""
import base64
import io
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image
from kiara3.obs import OBS
from kiara3.obs_setup import prepare, idle, SCENE, SOURCE

if os.environ.get("KIARA_OBS_ISOLATED_CI") != "1" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("isolated CI only")
class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/live":
            self.send_error(404)
            return
        content = b'<!doctype html><html><body style="margin:0;background:rgb(37,171,82)"></body></html>'
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.send_header("Content-Length",str(len(content)))
        self.end_headers()
        self.wfile.write(content)
    def log_message(self,*args):
        pass

client=OBS({"host":"127.0.0.1","port":4465})
client.configure({"password":os.environ["KIARA_TEST_OBS_PASSWORD"]})
deadline=time.monotonic()+75
while time.monotonic()<deadline:
    try:
        version=client.request("GetVersion")
        print("OBS:",version.get("obsVersion"),"WebSocket:",version.get("obsWebSocketVersion"),flush=True)
        break
    except Exception:
        time.sleep(1)
else:
    raise RuntimeError("OBS isolado indisponivel")
idle(client.request)
collection="KIARA-OBS-SETUP-ISOLADO"
client.request("CreateSceneCollection",{"sceneCollectionName":collection})
deadline=time.monotonic()+15
while time.monotonic()<deadline:
    if client.request("GetSceneCollectionList").get("currentSceneCollectionName")==collection:
        break
    time.sleep(.25)
else:
    raise RuntimeError("Colecao isolada nao confirmada")
original=client.request("GetSceneList")
before={s["sceneName"]:client.request("GetSceneItemList",{"sceneName":s["sceneName"]})["sceneItems"] for s in original["scenes"]}
with ThreadingHTTPServer(("127.0.0.1",0),Page) as page:
    t=threading.Thread(target=page.serve_forever,daemon=True)
    t.start()
    try:
        ws=client._connect()
        try:
            result=prepare(lambda name,data=None:client._exchange(ws,name,data),page.server_port)
        finally:
            client._close(ws)
        assert result["verified"] is True and result["created"] is True and result["scene"]==SCENE and result["source"]==SOURCE,result
        for name,items in before.items():
            assert client.request("GetSceneItemList",{"sceneName":name})["sceneItems"]==items
        idle(client.request)
        client.scene(SCENE)
        assert client.request("GetSceneList")["currentProgramSceneName"]==SCENE
        # Check actual pixels of the isolated local browser source, not just API success.
        deadline=time.monotonic()+25
        observed=False
        while time.monotonic()<deadline:
            shot=client.request("GetSourceScreenshot",{"sourceName":SOURCE,"imageFormat":"png","imageWidth":320,"imageHeight":180})
            image=Image.open(io.BytesIO(base64.b64decode(shot["imageData"].split(",",1)[1]))).convert("RGB")
            pixel=image.getpixel((160,90))
            if all(abs(a-b)<=15 for a,b in zip(pixel,(37,171,82))):
                observed=True
                break
            time.sleep(.5)
        if not observed:
            raise AssertionError("Browser source configured, but synthetic page pixels not observed")
        ws=client._connect()
        try:
            second=prepare(lambda name,data=None:client._exchange(ws,name,data),page.server_port)
        finally:
            client._close(ws)
        assert second["verified"] and not second["created"]
        assert len(client.request("GetSceneItemList",{"sceneName":SCENE})["sceneItems"])==1
        assert client.request("GetInputMute",{"inputName":SOURCE})["inputMuted"] is True
        idle(client.request)
        print("PASS: OBS real, fonte navegador renderizada, cena preservada, preparacao repetivel, saidas inativas",flush=True)
    finally:
        page.shutdown()
        t.join(5)
