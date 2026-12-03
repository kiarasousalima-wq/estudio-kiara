"""R19 Bridge scene/source setup, adapted to the existing V11 OBS client.
Explicit local setup only. Never deletes sources, changes output settings or starts outputs.
"""
import json
import configparser
import os
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl

SCENE = "KIARA - AO VIVO"
SOURCE = "KIARA - Navegador"


def local_settings(root=None):
    """Read only the current Windows user's OBS settings; never change them."""
    if root is None:
        if os.name != "nt" or not os.environ.get("APPDATA"):
            raise ValueError("Configuração local do OBS indisponível.")
        root = Path(os.environ["APPDATA"])
    folder = Path(root) / "obs-studio"
    modern = folder / "plugin_config/obs-websocket/config.json"
    try:
        if modern.exists():
            with modern.open("rb") as handle:
                raw = handle.read(65537)
            if len(raw) > 65536:
                raise ValueError()
            data = json.loads(raw)
            if type(data) is not dict:
                raise ValueError()
        else:
            with (folder / "global.ini").open("rb") as handle:
                raw = handle.read(1024*1024+1)
            if len(raw) > 1024*1024:
                raise ValueError()
            parser = configparser.ConfigParser(interpolation=None, strict=True)
            parser.read_string(raw.decode("utf-8-sig"))
            section = parser["OBSWebSocket"]
            data = {"server_enabled": section.getboolean("ServerEnabled"),
                    "auth_required": section.getboolean("AuthRequired"),
                    "server_port": section.getint("ServerPort"),
                    "server_password": section.get("ServerPassword")}
    except (OSError, ValueError, UnicodeError, KeyError, configparser.Error):
        raise ValueError("Configuração local do OBS indisponível. Confira o servidor WebSocket.") from None
    if data.get("server_enabled") is not True or data.get("auth_required") is not True:
        raise ValueError("Servidor WebSocket e autenticação devem estar habilitados no OBS.")
    port, password = data.get("server_port"), data.get("server_password")
    if type(port) is not int or not 1 <= port <= 65535 or not isinstance(password, str) or not 0 < len(password) <= 4096:
        raise ValueError("Configuração WebSocket incompleta.")
    return {"host": "127.0.0.1", "port": port, "password": password}


def same_output(value, port):
    try:
        if not isinstance(value, str):
            return False
        u = urlsplit(value)
        return (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
                and u.port == port and u.path.rstrip("/") == "/live"
                and u.username is None and u.password is None and not u.fragment)
    except ValueError:
        return False


def idle(request):
    for name in ("GetStreamStatus", "GetRecordStatus"):
        if request(name).get("outputActive") is not False:
            raise ValueError("Pare transmissão e gravação antes de preparar o OBS.")
    available = request("GetVersion").get("availableRequests")
    if not isinstance(available, list):
        raise ValueError("Capacidades OBS não verificadas.")
    for name in ("GetReplayBufferStatus", "GetVirtualCamStatus"):
        if name in available:
            try:
                state = request(name)
            except RuntimeError as exc:
                if f"OBS recusou o comando {name} (código 604)." in str(exc):
                    continue
                raise
            if state.get("outputActive") is not False:
                raise ValueError("Pare câmera virtual e buffer de replay antes de preparar o OBS.")


def prepare(request, port):
    idle(request)
    scenes = [s["sceneName"] for s in request("GetSceneList")["scenes"]]
    inputs = request("GetInputList")["inputs"]
    matches = []
    for item in inputs:
        if item.get("inputKind") == "browser_source":
            cfg = request("GetInputSettings", {"inputName": item["inputName"]})["inputSettings"]
            # Explicit local preparation may migrate the previous V12 URL.
            if same_output(cfg.get("url"), port) or (port == 8815 and any(same_output(cfg.get("url"),p) for p in (8790,8813,8814))):
                query = parse_qsl(urlsplit(cfg["url"]).query, keep_blank_values=True)
                if any(k != "v" for k, _ in query) or len(query) > 1:
                    raise ValueError("A fonte local usa parâmetros especiais (ex.: prévia). Preserve a configuração e confira no OBS.")
                matches.append(item["inputName"])
    if len(matches) > 1:
        raise ValueError("Mais de uma fonte Kiara encontrada. Nenhuma alteração aplicada.")
    items = {name: request("GetSceneItemList", {"sceneName": name})["sceneItems"] for name in scenes}
    if any(i.get("isGroup") or i.get("sourceType") == "OBS_SOURCE_TYPE_SCENE" for rows in items.values() for i in rows):
        raise ValueError("Cenas aninhadas ou grupos encontrados. Preparação automática bloqueada para preservar a composição.")
    if matches:
        source = matches[0]
        owners = [(name, i) for name, rows in items.items() for i in rows if i.get("sourceName") == source]
        if len(owners) != 1 or len(items[owners[0][0]]) != 1:
            raise ValueError("Fonte Kiara compartilhada ou cena com outras fontes. Nenhuma alteração aplicada.")
        scene, entry = owners[0]
        item_id = entry["sceneItemId"]
        create = False
    else:
        scene, source, create = SCENE, SOURCE, True
        if any(i.get("inputName") in (scene, source) for i in inputs) or source in scenes or items.get(scene):
            raise ValueError("Nome reservado da Kiara em uso por outra composição. Nenhuma alteração aplicada.")
    video = request("GetVideoSettings")
    width, height = video.get("baseWidth"), video.get("baseHeight")
    if type(width) is not int or type(height) is not int or min(width, height) <= 0:
        raise ValueError("Tamanho da tela OBS não confirmado.")
    url = f"http://127.0.0.1:{port}/live"
    settings = {"url": url, "is_local_file": False, "width": 1920, "height": 1080,
                "fps": 30, "reroute_audio": True, "shutdown": True, "restart_when_active": False}
    idle(request)
    if create:
        if scene not in scenes:
            request("CreateScene", {"sceneName": scene})
        item_id = request("CreateInput", {"sceneName": scene, "inputName": source,
            "inputKind": "browser_source", "inputSettings": settings, "sceneItemEnabled": True})["sceneItemId"]
        request("SetInputMute", {"inputName": source, "inputMuted": True})
        request("SetInputVolume", {"inputName": source, "inputVolumeMul": 1.0})
    else:
        request("SetInputSettings", {"inputName": source, "inputSettings": settings, "overlay": True})
    selector = {"sceneName": scene, "sceneItemId": item_id}
    transform = {"positionX": 0.0, "positionY": 0.0, "alignment": 5, "rotation": 0.0,
                 "cropLeft": 0, "cropRight": 0, "cropTop": 0, "cropBottom": 0,
                 "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": float(width),
                 "boundsHeight": float(height), "boundsAlignment": 0}
    request("SetSceneItemTransform", {**selector, "sceneItemTransform": transform})
    request("SetSceneItemEnabled", {**selector, "sceneItemEnabled": True})
    actual = request("GetInputSettings", {"inputName": source})
    rows = request("GetSceneItemList", {"sceneName": scene})["sceneItems"]
    observed = request("GetSceneItemTransform", selector)["sceneItemTransform"]
    if (actual.get("inputKind") != "browser_source" or any(actual["inputSettings"].get(k) != v for k,v in settings.items())
            or len(rows) != 1 or rows[0].get("sourceName") != source or rows[0].get("sceneItemId") != item_id
            or rows[0].get("sceneItemEnabled") is not True or any(observed.get(k) != v for k,v in transform.items())):
        raise RuntimeError("Configuração OBS não confirmada por leitura. Confira a cena antes de repetir.")
    muted = request("GetInputMute", {"inputName": source}).get("inputMuted")
    volume = request("GetInputVolume", {"inputName": source}).get("inputVolumeMul")
    if type(muted) is not bool or type(volume) not in (int, float):
        raise RuntimeError("Áudio da fonte não confirmado.")
    return {"scene": scene, "source": source, "url": url, "width": 1920, "height": 1080,
            "muted": muted, "volume": volume, "created": create, "verified": True}


def connect_and_prepare(server, allow_local_config):
    obs = server.obs
    previous = obs.config.copy()
    password, enabled = obs._password, obs._enabled
    try:
        try:
            obs.connect()
        except RuntimeError:
            if not allow_local_config:
                raise
            obs.connect(local_settings())
    except Exception:
        obs.configure({**previous, "password": password})
        obs._enabled = enabled
        raise
    ws = None
    try:
        ws = obs._connect()
        request = lambda name, data=None: obs._exchange(ws, name, data)
        if getattr(server,'release_identity',None):
            from .obs_four import prepare_four
            result=prepare_four(request,server.server_port)
        else:
            result = prepare(request, server.server_port)
        idle(request)
        return result
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(obs._safe_error(exc)) from None
    finally:
        obs._close(ws)
