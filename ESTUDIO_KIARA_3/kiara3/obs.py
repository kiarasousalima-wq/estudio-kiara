"""Controle opcional do OBS WebSocket 5. Senha somente em variável de ambiente."""

from __future__ import annotations

import base64
import hashlib
import json
import os


class OBS:
    def __init__(self, config):
        self.config = config

    def _connect(self):
        try:
            from websockets.sync.client import connect
        except ImportError as exc:
            raise RuntimeError("Instale a dependência websockets para controle direto do OBS") from exc
        url = self.config.get("url", "ws://127.0.0.1:4455")
        if not url.startswith(("ws://127.0.0.1:", "ws://localhost:")):
            raise ValueError("O OBS deve estar no computador local")
        ws = connect(url, open_timeout=3, close_timeout=2)
        try:
            hello = json.loads(ws.recv(timeout=3))
            if hello.get("op") != 0:
                raise RuntimeError("Resposta inicial inválida do OBS")
            data = {"rpcVersion": 1}
            auth = hello.get("d", {}).get("authentication")
            if auth:
                password = os.environ.get("KIARA_OBS_PASSWORD", "")
                if not password:
                    raise RuntimeError("Defina KIARA_OBS_PASSWORD no ambiente")
                secret = base64.b64encode(hashlib.sha256((password + auth["salt"]).encode()).digest()).decode()
                data["authentication"] = base64.b64encode(
                    hashlib.sha256((secret + auth["challenge"]).encode()).digest()).decode()
            ws.send(json.dumps({"op": 1, "d": data}))
            identified = json.loads(ws.recv(timeout=3))
            if identified.get("op") != 2:
                raise RuntimeError("OBS recusou a autenticação")
            return ws
        except Exception:
            ws.close()
            raise

    def request(self, name, data=None):
        ws = self._connect()
        try:
            ws.send(json.dumps({"op": 6, "d": {"requestType": name,
                        "requestId": os.urandom(8).hex(), "requestData": data or {}}}))
            for _ in range(5):
                reply = json.loads(ws.recv(timeout=4))
                if reply.get("op") == 7:
                    payload = reply["d"]
                    if not payload["requestStatus"]["result"]:
                        raise RuntimeError(payload["requestStatus"].get("comment", "Comando OBS recusado"))
                    return payload.get("responseData", {})
            raise RuntimeError("OBS não respondeu ao comando")
        finally:
            ws.close()

    def status(self):
        scenes = self.request("GetSceneList")
        stream = self.request("GetStreamStatus")
        return {"connected": True, "scene": scenes.get("currentProgramSceneName"),
                "scenes": [s["sceneName"] for s in scenes.get("scenes", [])],
                "streaming": stream.get("outputActive", False)}

    def scene(self, name):
        if name not in self.status()["scenes"]:
            raise ValueError("Cena não encontrada no OBS")
        self.request("SetCurrentProgramScene", {"sceneName": name})
