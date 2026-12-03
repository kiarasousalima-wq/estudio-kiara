"""Controle local OBS WebSocket 5, com credencial apenas na sessão/ambiente.

As conexões de transporte são curtas por comando. ``disconnect`` desabilita
novos comandos e esquece a senha digitada; não encerra a transmissão do OBS.
"""

from __future__ import annotations

import base64
from copy import deepcopy
import hashlib
import json
import os
import re
import socket
import threading
import time
from urllib.parse import urlsplit


PHASES = ("espera", "resultados", "emergencia", "encerrada")
TIMEOUT = 2
PANEL_TCP_TIMEOUT = 0.5


class OBS:
    def __init__(self, config):
        self._lock = threading.RLock()
        self._password = None
        self._enabled = True  # Preserve existing environment-password automation.
        self.config = {"url": "ws://127.0.0.1:4455", "host": "127.0.0.1", "port": 4455,
                       "scene_map": {phase: "" for phase in PHASES}}
        # Never import a password from public configuration.
        self.configure({key: value for key, value in (config or {}).items() if key != "password"})

    @staticmethod
    def _port(value):
        if isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,5}", str(value)):
            raise ValueError("Porta OBS inválida: use um inteiro entre 1 e 65535")
        port = int(value)
        if not 1 <= port <= 65535:
            raise ValueError("Porta OBS inválida: use um inteiro entre 1 e 65535")
        return port

    def configure(self, data):
        """Atomically update safe options; return a detached, persistable config."""
        if not isinstance(data, dict):
            raise ValueError("Configuração OBS inválida")
        with self._lock:
            host, port = self.config["host"], self.config["port"]
            if "url" in data:
                url = data["url"]
                # Earlier versions accepted the equivalent local root URL.
                # Canonicalize one terminal slash, without permitting paths.
                if isinstance(url, str) and url.endswith("/"):
                    url = url[:-1]
                if not isinstance(url, str) or not re.fullmatch(r"ws://(?:127\.0\.0\.1|localhost|\[::1\]):[0-9]{1,5}", url):
                    raise ValueError("OBS deve usar ws://localhost:porta, sem caminhos, credenciais ou parâmetros")
                parsed = urlsplit(url)
                host, port = parsed.hostname, self._port(parsed.port)
            if "host" in data:
                host = data["host"]
            if not isinstance(host, str) or host not in {"127.0.0.1", "localhost", "::1"}:
                raise ValueError("O OBS deve estar no computador local (127.0.0.1, localhost ou ::1)")
            if "port" in data:
                port = self._port(data["port"])
            mapping = deepcopy(self.config["scene_map"])
            if "scene_map" in data:
                supplied = data["scene_map"]
                if not isinstance(supplied, dict) or set(supplied) - set(PHASES):
                    raise ValueError("Mapa de cenas OBS inválido")
                for phase, name in supplied.items():
                    if not isinstance(name, str) or len(name) > 256 or any(ord(c) < 32 for c in name):
                        raise ValueError("Nome de cena OBS inválido")
                    mapping[phase] = name
            password = data.get("password", self._password)
            if password is not None and (not isinstance(password, str) or len(password) > 4096):
                raise ValueError("Senha OBS inválida")
            url_host = f"[{host}]" if host == "::1" else host
            self.config = {"url": f"ws://{url_host}:{port}", "host": host, "port": port, "scene_map": mapping}
            self._password = password
            return deepcopy(self.config)

    def _safe_error(self, exc):
        # Never return raw WebSocket exception strings: remote data can contain secrets.
        received = getattr(exc, "rcvd", None)
        if getattr(received, "code", None) == 4009:
            return "OBS recusou a senha. Confira a senha do servidor WebSocket no OBS."
        if isinstance(exc, TimeoutError):
            return "OBS excedeu o tempo de resposta. Confira o servidor WebSocket e a porta."
        if isinstance(exc, (ConnectionError, OSError)):
            return "Não foi possível conectar ao OBS. Abra o OBS e habilite o servidor WebSocket em Ferramentas."
        if isinstance(exc, RuntimeError):
            return str(exc)
        return "Falha no protocolo OBS WebSocket 5. Confira o servidor e a senha no OBS."

    @staticmethod
    def _close(ws):
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass  # Closing a short-lived socket must not mask a safe result/error.

    def _connect(self, *, panel_probe=False):
        if not self._enabled:
            raise RuntimeError("Controle OBS desconectado. Use Conectar para retomar.")
        try:
            from websockets.sync.client import connect
        except ImportError as exc:
            raise RuntimeError("Dependência OBS ausente. Instale com: python -m pip install -r requirements-obs.txt") from exc
        if panel_probe:
            # Only the local status display uses a short TCP deadline. Reuse the
            # very same socket for WebSocket negotiation: no extra connection,
            # no credentials sent until the original protocol handshake.
            sock = socket.create_connection((self.config["host"], self.config["port"]),
                                            timeout=PANEL_TCP_TIMEOUT)
            try:
                sock.settimeout(None)
                ws = connect(self.config["url"], sock=sock, open_timeout=TIMEOUT, close_timeout=1)
            except BaseException:
                sock.close()
                raise
        else:
            ws = connect(self.config["url"], open_timeout=TIMEOUT, close_timeout=1)
        try:
            hello = json.loads(ws.recv(timeout=TIMEOUT))
            if hello.get("op") != 0:
                raise RuntimeError("Resposta inicial inválida. É necessário OBS WebSocket 5 (OBS 28 ou superior).")
            data = {"rpcVersion": 1, "eventSubscriptions": 0}
            auth = hello.get("d", {}).get("authentication")
            if auth:
                password = self._password if self._password is not None else os.environ.get("KIARA_OBS_PASSWORD", "")
                if not password:
                    raise RuntimeError("Informe a senha WebSocket do OBS no painel ou em KIARA_OBS_PASSWORD.")
                secret = base64.b64encode(hashlib.sha256((password + auth["salt"]).encode()).digest()).decode()
                data["authentication"] = base64.b64encode(hashlib.sha256((secret + auth["challenge"]).encode()).digest()).decode()
            ws.send(json.dumps({"op": 1, "d": data}))
            if json.loads(ws.recv(timeout=TIMEOUT)).get("op") != 2:
                raise RuntimeError("OBS recusou a senha. Confira a senha do servidor WebSocket no OBS.")
            return ws
        except Exception:
            self._close(ws)
            raise

    def _exchange(self, ws, name, data=None):
        request_id = os.urandom(12).hex()
        ws.send(json.dumps({"op": 6, "d": {"requestType": name, "requestId": request_id, "requestData": data or {}}}))
        deadline = time.monotonic() + TIMEOUT
        for _ in range(40):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            reply = json.loads(ws.recv(timeout=remaining))
            payload = reply.get("d", {})
            if reply.get("op") != 7 or payload.get("requestId") != request_id:
                continue
            if payload.get("requestType") != name:
                raise RuntimeError("OBS respondeu com um tipo de comando inesperado.")
            if not payload.get("requestStatus", {}).get("result"):
                code = payload.get("requestStatus", {}).get("code")
                code = code if type(code) is int else "desconhecido"
                raise RuntimeError(f"OBS recusou o comando {name} (código {code}). Confira a cena e as permissões no OBS.")
            return payload.get("responseData", {})
        raise RuntimeError("OBS não respondeu ao comando solicitado no tempo esperado.")

    def request(self, name, data=None):
        with self._lock:
            ws = None
            try:
                ws = self._connect()
                return self._exchange(ws, name, data)
            except Exception as exc:
                raise RuntimeError(self._safe_error(exc)) from exc
            finally:
                self._close(ws)

    def _base_status(self):
        password = self._password if self._password is not None else os.environ.get("KIARA_OBS_PASSWORD", "")
        return {"connected": False, "enabled": self._enabled, "scene": None, "scenes": [], "streaming": False,
                "config": deepcopy(self.config), "password_configured": bool(password), "password_storage": "session"}

    def status(self, *, panel_probe=False):
        with self._lock:
            status = self._base_status()
            if not self._enabled:
                return status
            ws = None
            try:
                ws = self._connect(panel_probe=True) if panel_probe else self._connect()
                scenes = self._exchange(ws, "GetSceneList")
                stream = self._exchange(ws, "GetStreamStatus")
                status.update(connected=True, scene=scenes.get("currentProgramSceneName"),
                              scenes=[s["sceneName"] for s in scenes.get("scenes", [])],
                              streaming=stream.get("outputActive", False))
            except Exception as exc:
                status["error"] = self._safe_error(exc)
            finally:
                self._close(ws)
            return status

    def connect(self, data=None):
        with self._lock:
            if data is not None:
                self.configure(data)
            self._enabled = True
            status = self.status()
            if not status["connected"]:
                raise RuntimeError(status.get("error", "Não foi possível conectar ao OBS"))
            return status

    def disconnect(self):
        with self._lock:
            self._enabled = False
            self._password = None
            return self._base_status()

    def scene(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("Cena inválida")
        with self._lock:
            scenes = self.request("GetSceneList").get("scenes", [])
            if name not in [s.get("sceneName") for s in scenes]:
                raise ValueError("Cena não encontrada no OBS")
            return self.request("SetCurrentProgramScene", {"sceneName": name})
