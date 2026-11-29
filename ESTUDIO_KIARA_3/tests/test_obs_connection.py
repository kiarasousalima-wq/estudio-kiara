import base64
import hashlib
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from kiara3.obs import OBS


class FakeSocket:
    def __init__(self, auth=True, reject=False, unrelated=False, timeout=False):
        self.auth = auth
        self.reject = reject
        self.unrelated = unrelated
        self.timeout = timeout
        self.frames = [{"op": 0, "d": {"rpcVersion": 1}}]
        if auth:
            self.frames[0]["d"]["authentication"] = {"salt": "salt", "challenge": "challenge"}
        self.sent = []
        self.closed = False

    def send(self, raw):
        frame = json.loads(raw)
        self.sent.append(frame)
        if frame["op"] == 1:
            self.frames.append({"op": 9 if self.reject else 2, "d": {}})
        if frame["op"] == 6:
            d = frame["d"]
            if self.unrelated:
                self.frames.append({"op": 7, "d": {"requestId": "someone-else", "requestStatus": {"result": True}, "responseData": {"wrong": True}}})
            result = {"GetSceneList": {"currentProgramSceneName": "Espera", "scenes": [{"sceneName": "Espera"}, {"sceneName": "Resultados"}]}, "GetStreamStatus": {"outputActive": True}}.get(d["requestType"], {})
            self.frames.append({"op": 7, "d": {"requestId": d["requestId"], "requestType": d["requestType"], "requestStatus": {"result": True}, "responseData": result}})

    def recv(self, timeout=None):
        if self.timeout:
            raise TimeoutError()
        return json.dumps(self.frames.pop(0))

    def close(self):
        self.closed = True


class OBSConnectionTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def socket_factory(self, **options):
        self.sockets = []
        def connect(*args, **kwargs):
            ws = FakeSocket(**options)
            self.sockets.append(ws)
            return ws
        module = types.ModuleType("websockets.sync.client")
        module.connect = connect
        return patch.dict(sys.modules, {"websockets.sync.client": module})

    def test_session_configuration_does_not_expose_password(self):
        source = {"url": "ws://127.0.0.1:4455"}
        obs = OBS(source)
        config = obs.configure({"host": "localhost", "port": "4456", "password": "private-value", "scene_map": {"espera": "Espera"}})
        self.assertEqual(config["url"], "ws://localhost:4456")
        self.assertNotIn("password", config)
        self.assertNotIn("private-value", json.dumps(obs.config))
        self.assertNotIn("password", source)
        config["scene_map"]["espera"] = "not-saved"
        self.assertEqual(obs.config["scene_map"]["espera"], "Espera")

    def test_rejects_remote_urls_and_url_paths(self):
        for url in ["ws://127.0.0.1:4455/evil", "ws://localhost:4455?x=1", "ws://127.0.0.1:4455@evil.test", "ws://127.0.0.1.evil.test:4455", "wss://localhost:4455", "ws://localhost:4455#x", "ws://user:secret@localhost:4455", "ws://192.168.0.2:4455"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                OBS({}).configure({"url": url})
        for value in [True, 0, 65536, 4455.1, "4455/path"]:
            with self.subTest(port=value), self.assertRaises(ValueError):
                OBS({}).configure({"port": value})

    def test_v5_authentication_status_and_response_ids(self):
        with self.socket_factory(unrelated=True):
            obs = OBS({})
            status = obs.connect({"password": "private-value"})
            self.assertTrue(status["connected"])
            self.assertEqual(status["scenes"], ["Espera", "Resultados"])
            self.assertTrue(status["streaming"])
            secret = base64.b64encode(hashlib.sha256(b"private-valuesalt").digest()).decode()
            expected = base64.b64encode(hashlib.sha256((secret + "challenge").encode()).digest()).decode()
            self.assertEqual(self.sockets[0].sent[0]["d"]["authentication"], expected)
            self.assertNotIn("private-value", json.dumps(status))
            self.assertTrue(self.sockets[0].closed)

    def test_disconnect_disables_requests_and_clears_session_password(self):
        with self.socket_factory():
            obs = OBS({})
            obs.connect({"password": "private-value"})
            count = len(self.sockets)
            status = obs.disconnect()
            self.assertFalse(status["connected"])
            self.assertFalse(status["password_configured"])
            self.assertFalse(obs.status()["connected"])
            with self.assertRaisesRegex(RuntimeError, "desconectado"):
                obs.request("GetSceneList")
            self.assertEqual(len(self.sockets), count)

    def test_invalid_scene_is_not_sent_and_valid_scene_is_sent(self):
        with self.socket_factory(auth=False):
            obs = OBS({})
            with self.assertRaisesRegex(ValueError, "encontrada"):
                obs.scene("Missing")
            obs.scene("Resultados")
            requests = [f["d"] for s in self.sockets for f in s.sent if f["op"] == 6]
            self.assertEqual([r["requestData"] for r in requests if r["requestType"] == "SetCurrentProgramScene"], [{"sceneName": "Resultados"}])

    def test_missing_password_wrong_password_timeout_and_connection_refused(self):
        for options, data, message in [({}, {}, "senha"), ({"reject": True}, {"password": "secret"}, "senha"), ({"timeout": True}, {}, "tempo")]:
            with self.subTest(options=options), self.socket_factory(**options):
                obs = OBS({})
                obs.configure(data)
                status = obs.status()
                self.assertFalse(status["connected"])
                self.assertIn(message, status["error"].lower())
                self.assertTrue(self.sockets[-1].closed)
        with patch.object(OBS, "_connect", side_effect=ConnectionRefusedError()):
            status = OBS({}).status()
            self.assertFalse(status["connected"])
            self.assertIn("WebSocket", status["error"])

    def test_missing_dependency_is_actionable(self):
        with patch.dict(sys.modules, {"websockets.sync.client": None}):
            status = OBS({}).status()
            self.assertFalse(status["connected"])
            self.assertIn("requirements-obs.txt", status["error"])

    def test_environment_password_remains_compatible(self):
        with patch.dict(os.environ, {"KIARA_OBS_PASSWORD": "environment-secret"}), self.socket_factory():
            obs = OBS({"password": "ignored-public-secret"})
            status = obs.status()
            self.assertTrue(status["connected"])
            self.assertNotIn("environment-secret", json.dumps(status))
            self.assertNotIn("ignored-public-secret", json.dumps(status))

    def test_close_failure_does_not_break_safe_status(self):
        with self.socket_factory(auth=False):
            with patch.object(FakeSocket, "close", side_effect=OSError("private-value")):
                status = OBS({}).status()
                self.assertTrue(status["connected"])
                self.assertNotIn("private-value", json.dumps(status))

    def test_authentication_close_code_has_clear_safe_error(self):
        class Closed(Exception):
            rcvd = types.SimpleNamespace(code=4009)
        with patch.object(OBS, "_connect", side_effect=Closed("private-value")):
            status = OBS({}).status()
            self.assertIn("senha", status["error"])
            self.assertNotIn("private-value", json.dumps(status))

    def test_invalid_scene_map_does_not_update_session_config(self):
        obs = OBS({})
        for mapping in [[], {"bad": "Name"}, {"espera": 1}, {"espera": "bad\nname"}]:
            with self.subTest(mapping=mapping), self.assertRaises(ValueError):
                obs.configure({"password": "not-saved", "scene_map": mapping})
        self.assertFalse(obs.status()["password_configured"])


class OBSHTTPProtocolTests(unittest.TestCase):
    """Real localhost HTTP/WebSocket transport, with an OBS v5 simulator."""

    def setUp(self):
        try:
            from websockets.sync.server import serve
            from websockets.exceptions import ConnectionClosed
        except ImportError:
            self.skipTest("OBS opcional: instale requirements-obs.txt para ensaio de protocolo local")
        from kiara3.server import KiaraServer
        from kiara3.storage import Store
        self.current_scene = "Espera"
        self.commands = []
        secret = base64.b64encode(hashlib.sha256(b"session-secretsalt").digest()).decode()
        expected = base64.b64encode(hashlib.sha256((secret + "challenge").encode()).digest()).decode()

        def simulate_obs(ws):
            try:
                ws.send(json.dumps({"op": 0, "d": {"rpcVersion": 1, "authentication": {"salt": "salt", "challenge": "challenge"}}}))
                identify = json.loads(ws.recv(timeout=3))
                if identify.get("op") != 1 or identify.get("d", {}).get("authentication") != expected:
                    ws.close(code=4009, reason="Authentication failed")
                    return
                ws.send(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
                for raw in ws:
                    request = json.loads(raw)["d"]
                    kind = request["requestType"]
                    self.commands.append(request)
                    result = {}
                    if kind == "GetSceneList":
                        result = {"currentProgramSceneName": self.current_scene, "scenes": [{"sceneName": "Espera"}, {"sceneName": "Resultados"}]}
                    elif kind == "GetStreamStatus":
                        result = {"outputActive": False}
                    elif kind == "SetCurrentProgramScene":
                        self.current_scene = request["requestData"]["sceneName"]
                    # A response from another request must never satisfy this request.
                    ws.send(json.dumps({"op": 7, "d": {"requestId": "unrelated", "requestType": kind, "requestStatus": {"result": True}, "responseData": {"wrong": True}}}))
                    ws.send(json.dumps({"op": 7, "d": {"requestId": request["requestId"], "requestType": kind, "requestStatus": {"result": True, "code": 100}, "responseData": result}}))
            except ConnectionClosed:
                pass

        self.ws_server = serve(simulate_obs, "127.0.0.1", 0)
        self.ws_thread = threading.Thread(target=self.ws_server.serve_forever, daemon=True)
        self.ws_thread.start()
        self.addCleanup(self.close_ws)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "test.sqlite3")
        self.addCleanup(self.store.close)
        self.config_path = Path(self.tmp.name) / "config.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.server = KiaraServer(("127.0.0.1", 0), self.store, {"sources": [], "obs": {}}, self.config_path)
        self.http_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.http_thread.start()
        self.addCleanup(self.close_http)

    def close_ws(self):
        self.ws_server.shutdown()
        self.ws_thread.join(timeout=3)

    def close_http(self):
        self.server.shutdown()
        self.server.server_close()
        self.http_thread.join(timeout=3)

    def req(self, path, data=None, token=True):
        headers = {}
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            headers = {"Content-Type": "application/json", "X-Kiara-Token": self.server.token if token else "invalid"}
        with urlopen(Request(f"http://127.0.0.1:{self.server.server_port}{path}", body, headers), timeout=10) as response:
            return json.load(response)

    def test_http_connect_scene_map_scene_disconnect_and_auth_failure(self):
        port = self.ws_server.socket.getsockname()[1]
        connect = {"host": "127.0.0.1", "port": port, "password": "session-secret"}
        with self.assertRaises(HTTPError) as rejected:
            self.req("/api/obs/connect", connect, token=False)
        self.assertEqual(rejected.exception.code, 403)
        status = self.req("/api/obs/connect", connect)
        self.assertTrue(status["connected"])
        self.assertEqual(status["scene"], "Espera")
        self.assertEqual(status["scenes"], ["Espera", "Resultados"])
        self.req("/api/obs/config", {"scene_map": {"espera": "Espera", "resultados": "Resultados"}})
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertNotIn("password", config["obs"])
        self.assertNotIn("session-secret", self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(config["obs"]["scene_map"]["resultados"], "Resultados")
        self.req("/api/obs/scene", {"name": "Resultados"})
        self.assertEqual(self.req("/api/obs")["scene"], "Resultados")
        self.assertEqual(self.server.obs_manual_scene, "Resultados")
        self.req("/api/obs/auto", {})
        self.assertIsNone(self.server.obs_manual_scene)
        disconnected = self.req("/api/obs/disconnect", {})
        self.assertFalse(disconnected["connected"])
        self.assertFalse(disconnected["password_configured"])
        self.assertFalse(self.req("/api/obs")["connected"])
        with self.assertRaises(HTTPError) as rejected:
            self.req("/api/obs/connect", {**connect, "password": "incorrect-private-secret"})
        self.assertEqual(rejected.exception.code, 503)
        error = json.load(rejected.exception)
        self.assertIn("senha", error["error"])
        self.assertNotIn("incorrect-private-secret", json.dumps(error))
        self.assertNotIn("incorrect-private-secret", self.config_path.read_text(encoding="utf-8"))
        for url in ("ws://example.test:4455", f"ws://127.0.0.1:{port}/bad"):
            with self.assertRaises(HTTPError) as rejected:
                self.req("/api/obs/config", {"url": url})
            self.assertEqual(rejected.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
