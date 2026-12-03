"""Servidor local único do Estúdio Kiara 3.0."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import secrets
import tempfile
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .backup import make_backup
from .core import TZ, historical_results, on_air, parse_time, presentation
from .calendar import expand_calendar, reference_agenda, upgrade_reference_agenda
from .obs import OBS
from .obs_credentials import OBSCredentials
from .obs_coordinator import ObsCoordinator
from .mobile_admin import MobileAdmin
from .sources import Poller, upgrade_default_sources
from .stats import StatsFeed
from .storage import Store
from .live_channels import LIVE_CHANNELS
from .predictions import Predictions, extract_pdf, parse_text
from .capture import capture_status, decode_payload, process_capture
from .recognition_lab import run_test as recognition_test
from .production_settings import ProductionSettings
from . import __version__

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"


def persist_config(path, config):
    fd, temp_path = tempfile.mkstemp(prefix="kiara-config-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(config, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


class KiaraServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, address, store, config, config_path=None):
        super().__init__(address, Handler)
        self.store = store
        self.predictions = Predictions(store)
        self.production = ProductionSettings(Path(store.path).parent)
        self.token = secrets.token_urlsafe(32)
        self.config = config
        self.config_path = Path(config_path) if config_path else None
        self.poller = Poller(store, config.get("sources", []))
        self.stats = StatsFeed()
        self.obs = OBS(config.get("obs", {}))
        self.obs_credentials = OBSCredentials(Path(store.path).parent, self.obs)
        self.stop_event = threading.Event()
        self.obs_sync_status = {"status": "desativado"}
        self.obs_manual_scene = None
        self.obs_coordinator = ObsCoordinator(self)
        from .obs_auto import AutoOBS
        self.obs_auto = AutoOBS(self)
        self.mobile_admin = MobileAdmin(self,Path(store.path).parent / 'mobile_operacional_v1')
        self.coordinator_status = {"status": "iniciando"}
        self.backup_status = {"status": "aguardando"}
        self.backup_dir = Path(store.path).parent / "backups"

    def save_agenda(self, agenda):
        today = datetime.now(TZ).date()
        desired = expand_calendar(agenda, today)
        updated = {**self.config, "agenda": agenda, "schedule_initialized": True, "schedule_revision": 2}
        if self.config_path:
            persist_config(self.config_path, updated)
        self.config = updated
        self.store.sync_calendar(desired, today)
        self.store.sync_publications()

    def start_poller(self):
        threading.Thread(target=self._coordinate, daemon=True).start()
        if self.poller.sources:
            threading.Thread(target=self.poller.run, args=(self.stop_event,), daemon=True).start()
        threading.Thread(target=self.stats.run, args=(self.stop_event,), daemon=True).start()
        threading.Thread(target=self._backup_loop, daemon=True).start()
        threading.Thread(target=self._sync_scenes, daemon=True).start()

    def _coordinate(self):
        last_calendar_day = None
        while not self.stop_event.is_set():
            try:
                today = datetime.now(TZ).date()
                if today != last_calendar_day:
                    desired = expand_calendar(self.config.get("agenda", {}), today)
                    self.store.sync_calendar(desired, today)
                    last_calendar_day = today
                self.store.sync_publications()
                self.coordinator_status = {"status": "ok"}
            except Exception as exc:
                self.coordinator_status = {"status": "falha", "detail": str(exc)[:160]}
            self.stop_event.wait(1)

    def _backup_loop(self):
        cfg = self.config.get("backup", {})
        hours = max(0.01, float(cfg.get("hours", 6)))
        keep = int(cfg.get("keep", 14))
        while not self.stop_event.is_set():
            try:
                path = make_backup(self.store, self.backup_dir, keep)
                self.backup_status = {"status": "ok", "file": path.name,
                                      "at": datetime.now(TZ).isoformat(timespec="seconds")}
            except Exception as exc:
                self.backup_status = {"status": "falha", "detail": str(exc)[:160]}
            self.stop_event.wait(hours * 3600)

    def _sync_scenes(self):
        last_phase = None
        last_check = float("-inf")
        last_revision = None
        c = self.obs_coordinator
        while not self.stop_event.is_set():
            with c.lock:
                revision, manual = c.snapshot()
                scene_map = dict(self.obs.config.get("scene_map", {}))
                from .obs_four import SCENES
                managed = bool(getattr(self,"release_identity",None)) and scene_map==SCENES
                if managed and self.store.setting("hold") and manual is not None:
                    c.resume(revision)
                    revision,manual=c.snapshot()
                if not self.obs._enabled:
                    last_phase = None
                    self.obs_sync_status = {"status": "desconectado"}
                elif getattr(self,"release_identity",None) and (not managed or self.obs_auto.snapshot()["source"]!="pronta"):
                    last_phase=None
                    self.obs_sync_status={"status":"revisar","detail":"Quatro cenas ainda não verificadas. Prepare o OBS antes de retomar."}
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
                        "encerrada" if screen_mode == "closed" else "espera" if screen_mode == "waiting" else "resultados" if screen_mode == "results" else
                        presented["phase"])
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

    def control_revision(self):
        """A process-local pair for future authenticated control tickets."""
        with self.obs_coordinator.lock, self.store.lock:
            return self.store.control_revision, self.obs_coordinator.revision

    def server_close(self):
        if hasattr(self, "stop_event"):
            self.stop_event.set()
        try:
            if hasattr(self, "mobile_admin"):
                self.mobile_admin.close()
        finally:
            super().server_close()


class Handler(BaseHTTPRequestHandler):
    server: KiaraServer

    def log_message(self, fmt, *args):
        pass

    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, replace_token=False):
        if not path.is_file() or not path.resolve().is_relative_to(STATIC.resolve()):
            return self._json(404, {"error": "Arquivo não encontrado"})
        body = path.read_bytes()
        if replace_token:
            body = body.replace(b"__KIARA_TOKEN__", self.server.token.encode())
            if getattr(self.server,"release_identity",None):
                body = body.replace(b"Palpites Hoje da Kiara 4.2.1",b"Palpites Hoje da Kiara R2").replace(b"<span>4.2</span>",b"<span>R2</span>").replace(b"127.0.0.1:8790/live",b"127.0.0.1:8815/live")
                body = body.replace(b"INSTALAR_KIARA.bat",b"ABRIR_KIARA_R2.bat").replace(b"INICIAR_KIARA_3.bat",b"ABRIR_KIARA_R2.bat").replace(b"INSTALAR_CAPTURA.bat",b"preparador de voz separado").replace(b"ATUALIZAR_KIARA_3.bat",b"pacote identificado da nova versao")
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        # Local assets change at every update; caching the previous version leaves
        # new controls visible with old CSS/JS for up to an hour.
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _state(self):
        store = self.server.store
        events = store.events(limit=None)
        publishing, hold = store.setting("publishing"), store.setting("hold")
        now = datetime.now(TZ)
        panel_events = sorted(events, key=lambda event: (
            0 if parse_time(event["draw_at"]) >= now - timedelta(minutes=90) else 1,
            abs((parse_time(event["draw_at"]) - now).total_seconds())))[:100]
        presented = presentation(events, now, publishing, hold)
        selected = on_air(presented, now, store.focus_game())
        history = historical_results(events, publishing) if not hold else []
        external = self.server.stats.status()
        game = selected["game"]
        ranking = external.get(game) if game else None
        if game and (not ranking or ranking["status"] != "externo"):
            local = store.top5(game)
            ranking = local if local["status"] == "historico_local" else ranking
        return {"palpites": self.server.predictions.status(public=True), "version": __version__, "now": now.isoformat(timespec="seconds"),
                "publishing": publishing, "hold": hold,
                "presentation": presented, "on_air": {**selected, "ranking": ranking},
                "focus_game": store.focus_game(),
                "screen_mode": store.screen_mode(), "historical_results": history,
                "events": panel_events, "sources": self.server.poller.status(),
                "agenda": self.server.config.get("agenda", {}),
                "schedule_source": self.server.config.get("schedule_source", "Agenda cadastrada pelo operador"),
                "poll_cycle_seconds": self.server.poller.last_cycle_seconds,
                "external_rankings": external,
                "coordinator": self.server.coordinator_status,
                "backup": self.server.backup_status,
                "obs_sync": self.server.obs_sync_status,
                "obs_manual_scene": self.server.obs_manual_scene,
                "top5": {game: store.top5(game) for game in ("rio", "look", "federal")}}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/healthz":
            return self._json(200, {"ok": True, "version": __version__, **(getattr(self.server,"release_identity",None) or {})})
        if path == "/api/state":
            return self._json(200, self._state())
        if path == "/api/update":
            if getattr(self.server,"release_identity",None):
                return self._json(200,{"installed":"R2","error":"Atualização por pacote identificado; atualizador antigo desativado."})
            try:
                from . import updater
                info = updater.check(Path(__file__).resolve().parent.parent)
                return self._json(200, dict(info, installed=__version__))
            except Exception as exc:
                return self._json(200, {"error": str(exc)[:160], "installed": __version__})
        if path == "/api/live-channels":
            return self._json(200, {"items": LIVE_CHANNELS})
        if path == "/api/capture/status":
            return self._json(200, capture_status())
        if path == "/api/production":
            return self._json(200, self.server.production.read())
        if path == "/api/music":
            return self._json(200, self.server.production.music_list())
        if path.startswith("/media/music/"):
            try:
                file = self.server.production.music_path(path.removeprefix("/media/music/"))
                if not file.is_file():
                    return self._json(404, {"error": "Música não encontrada"})
                body = file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            except (ValueError, OSError):
                return self._json(404, {"error": "Música não encontrada"})
        if path == "/api/palpites":
            return self._json(200, {"items": self.server.predictions.status()})
        if path == "/api/audit":
            return self._json(200, {"items": self.server.store.audit()})
        if path == "/api/publications":
            return self._json(200, {"items": self.server.store.publications()})
        if path == "/api/metrics":
            return self._json(200, self.server.store.metrics())
        if path == "/api/calendar":
            return self._json(200, {"agenda": self.server.config.get("agenda", {}),
                                    "status": self.server.coordinator_status})
        if path == "/api/obs":
            try:
                with self.server.obs_coordinator.lock:
                    return self._json(200, {**self.server.obs.status(panel_probe=True), **self.server.obs_credentials.status(), "automatic": self.server.obs_auto.snapshot()})
            except Exception as exc:
                return self._json(200, {"connected": False, "error": str(exc)})
        if path in ("/", "/painel"):
            return self._file(STATIC / "painel.html", replace_token=True)
        if path in ("/live", "/live.html"):
            return self._file(STATIC / "live.html")
        if path.startswith("/static/"):
            return self._file(STATIC / path.removeprefix("/static/"))
        return self._json(404, {"error": "Página não encontrada"})

    def do_POST(self):
        path = urlparse(self.path).path
        origin = self.headers.get("Origin")
        port = self.server.server_port
        if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            return self._json(403, {"error": "Origem inválida"})
        if self.headers.get("X-Kiara-Token") != self.server.token:
            return self._json(403, {"error": "Abra o painel local para operar"})
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._json(415, {"error": "Envie JSON"})
        if path.startswith("/api/mobile/") or path in {"/api/obs/remember", "/api/obs/forget", "/api/obs/prepare-output"}:
            if (self.client_address[0] != "127.0.0.1" or self.headers.get_all("Host") not in ([f"127.0.0.1:{port}"], [f"localhost:{port}"])
                    or self.headers.get_all("X-Kiara-Token") != [self.server.token] or self.headers.get_all("Transfer-Encoding")
                    or len(self.headers.get_all("Content-Length") or []) != 1):
                return self._json(403, {"error": "Somente painel local"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = (28 * 1024 * 1024 if path == "/api/music" else
                     12 * 1024 * 1024 if path in {"/api/palpites/parse", "/api/capture", "/api/capture/test"} else 65536)
            if not 0 < size <= limit:
                raise ValueError("Tamanho da solicitação inválido")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Objeto JSON esperado")
            if path.startswith("/api/mobile/"):
                if size > 1024 or self.path != path:
                    raise ValueError("Solicitação Mobile inválida.")
                try:
                    out = self.server.mobile_admin.dispatch(path.removeprefix("/api/mobile/"),data)
                except ValueError:
                    return self._json(400, {"error": "Ação ou confirmação Mobile inválida."})
                except Exception:
                    return self._json(503, {"error": "Mobile indisponível. Confira a rede privada, a instalação e a autorização local."})
            elif path == "/api/capture/test":
                out = recognition_test(data)
            elif path == "/api/production":
                out = self.server.production.write(data)
            elif path == "/api/music":
                out = self.server.production.import_music(data.get("name"), data.get("payload"))
            elif path == "/api/capture":
                out=process_capture(self.server.store,data.get("event_id"),data.get("kind"),decode_payload(data.get("payload")),data.get("source"))
            elif path == "/api/palpites/parse":
                if data.get("pdf"):
                    try:raw=base64.b64decode(data["pdf"],validate=True)
                    except Exception:raise ValueError("PDF inválido")
                    out={"items":extract_pdf(raw),"requires_review":True}
                else:
                    text=data.get("text","")
                    if not isinstance(text,str) or len(text)>100000:raise ValueError("Texto muito grande")
                    out={"items":parse_text(text),"requires_review":True}
            elif path == "/api/palpites/save":
                out=self.server.predictions.save(data.get("event_id"),data.get("items"),data.get("visible",True))
            elif path == "/api/palpites/visibility":
                out=self.server.predictions.visibility(data.get("event_id"),data.get("visible"))
            elif path == "/api/events":
                out = {"id": self.server.store.add_event(data.get("game"), data.get("draw_at"), data.get("label"))}
            elif path == "/api/events/cancel":
                self.server.store.set_event_canceled(data.get("event_id"), data.get("canceled"), data.get("reason"))
                out = {"ok": True}
            elif path == "/api/calendar/weekly":
                agenda = {k: list(self.server.config.get("agenda", {}).get(k, []))
                          for k in ("weekly", "exceptions", "extra")}
                agenda["weekly"].append({"game": data.get("game"), "label": data.get("label"),
                                         "time": data.get("time"), "weekdays": data.get("weekdays")})
                self.server.save_agenda(agenda)
                out = {"ok": True}
            elif path == "/api/calendar/exception":
                agenda = {k: list(self.server.config.get("agenda", {}).get(k, []))
                          for k in ("weekly", "exceptions", "extra")}
                agenda["exceptions"].append({"date": data.get("date"), "game": data.get("game", "all"),
                                              "action": "skip"})
                self.server.save_agenda(agenda)
                out = {"ok": True}
            elif path == "/api/calendar/remove":
                kind, index = data.get("kind"), data.get("index")
                if kind not in {"weekly", "exceptions"} or type(index) is not int:
                    raise ValueError("Item de agenda inválido")
                agenda = {k: list(self.server.config.get("agenda", {}).get(k, []))
                          for k in ("weekly", "exceptions", "extra")}
                if index < 0 or index >= len(agenda[kind]):
                    raise ValueError("Item de agenda não encontrado")
                agenda[kind].pop(index)
                self.server.save_agenda(agenda)
                out = {"ok": True}
            elif path == "/api/observations":
                source_id = str(data.get("source_id") or "").strip().lower()
                if source_id in {s["id"].lower() for s in self.server.poller.sources}:
                    raise ValueError("Use outra identificação para a conferência manual; esta origem é automática")
                out = self.server.store.add_observation(data.get("event_id"), data.get("source_id"),
                                                        "manual", data.get("prizes"))
            elif path == "/api/provisional":
                out = self.server.store.add_provisional(data.get("event_id"), data.get("position"),
                                                        data.get("value"), data.get("source"))
            elif path == "/api/provisional/clear":
                out = self.server.store.clear_provisional(data.get("event_id"), data.get("position"))
            elif path == "/api/settings":
                with self.server.obs_coordinator.lock:
                    from .mobile_control import NativeBackend
                    backend=NativeBackend(self.server)
                    if data.get("key")=="hold" and type(data.get("value")) is bool and backend.managed_four():
                        action="ativar_emergencia" if data["value"] else "desativar_emergencia"
                        effect=backend.apply(action,backend.revision())
                        if effect!="verificado":
                            return self._json(503,{"error":"Estado OBS não confirmado. Confira Conectar OBS e as quatro cenas. A liberação não foi confirmada."})
                    else:
                        self.server.store.set_setting(data.get("key"), data.get("value"))
                out = {"ok": True}
            elif path == "/api/focus":
                with self.server.obs_coordinator.lock:
                    self.server.store.set_focus_game(data.get("game"))
                out = {"ok": True}
            elif path == "/api/screen":
                with self.server.obs_coordinator.lock:
                    self.server.store.set_screen_mode(data.get("mode"))
                out = {"ok": True}
            elif path in {"/api/obs/remember", "/api/obs/forget"}:
                if self.path != path or data != {"confirm": "LEMBRAR SENHA" if path.endswith("/remember") else "ESQUECER SENHA"}:
                    raise ValueError("Confirmação local necessária.")
                with self.server.obs_coordinator.lock, self.server.obs._lock:
                    vault = self.server.obs_credentials
                    out = vault.remember() if path.endswith("/remember") else vault.forget()
            elif path == "/api/obs/prepare-output":
                if self.path != path or set(data) != {"confirm", "use_local_config"} or data.get("confirm") != "PREPARAR KIARA" or type(data.get("use_local_config")) is not bool:
                    raise ValueError("Confirmação local necessária.")
                from .obs_setup import connect_and_prepare
                c = self.server.obs_coordinator
                with c.lock, self.server.obs._lock:
                    previous_url = self.server.obs.config["url"]
                    previous_password = self.server.obs._password
                    out = connect_and_prepare(self.server, data["use_local_config"])
                    if getattr(self.server,"release_identity",None):
                        from .obs_four import apply_map
                        out=apply_map(self.server,out)
                        self.server.obs_auto.prepare_attempted=True
                        self.server.obs_auto.set_state("conectado","Quatro cenas Kiara verificadas.","pronta")
                        if previous_url != self.server.obs.config["url"] or previous_password != self.server.obs._password:
                            self.server.obs_credentials.forget()
                        return self._json(200,out)
                    name = out["scene"]
                    safe_config = self.server.obs.config.copy()
                    if not any(safe_config["scene_map"].values()):
                        safe_config = {**safe_config, "scene_map": dict.fromkeys(("espera", "resultados", "emergencia", "encerrada"), name)}
                        out["map_created"] = True
                    else:
                        out["map_created"] = False
                    updated = {**self.server.config, "obs": safe_config}
                    if self.server.config_path:
                        persist_config(self.server.config_path, updated)
                    self.server.obs.configure(safe_config)
                    self.server.config = updated
                    if previous_url != safe_config["url"] or previous_password != self.server.obs._password:
                        self.server.obs_credentials.forget()
                    # Explicit local selection; coordinator owns the scene and verifies it.
                    if c.manual(name) != "observed":
                        raise RuntimeError("Fonte preparada, mas seleção da cena não confirmada.")
                    out["selected"] = True
            elif path == "/api/obs/setup-single-scene":
                # Explicit local setup only. Never infer a map when opening a panel,
                # never overwrite a custom map, never create or switch OBS scenes.
                if getattr(self.server,"release_identity",None):
                    raise ValueError("R2 usa quatro cenas. Use Preparar quatro cenas.")
                if data != {"confirm": "USAR CENA UNICA"}:
                    raise ValueError("Confirme o uso da mesma cena nas quatro fases.")
                c = self.server.obs_coordinator
                with c.lock, self.server.obs._lock:
                    status = self.server.obs.status()
                    names = status.get("scenes", [])
                    name = status.get("scene")
                    if (status.get("connected") is not True or status.get("streaming") is not False
                            or not isinstance(name, str) or not name.strip() or names != [name]):
                        raise ValueError("É necessário OBS conectado, transmissão parada e exatamente uma cena existente.")
                    previous = self.server.obs.config
                    if any(previous.get("scene_map", {}).values()):
                        raise ValueError("Mapa já configurado. Preserve as escolhas existentes.")
                    safe_config = {**previous, "scene_map": dict.fromkeys(
                        ("espera", "resultados", "emergencia", "encerrada"), name)}
                    updated = {**self.server.config, "obs": safe_config}
                    # Validate before writing; no credential is persisted.
                    from .obs import OBS
                    validated = OBS(safe_config).config
                    updated["obs"] = validated
                    if self.server.config_path:
                        persist_config(self.server.config_path, updated)
                    self.server.obs.configure(validated)
                    self.server.config = updated
                    c.invalidate()
                    # Do not release manual ownership or emergency implicitly.
                    out = {"ok": True, "config": validated, "scene": name}
            elif path in {"/api/obs/connect", "/api/obs/config"}:
                c = self.server.obs_coordinator
                with c.lock:
                    c.invalidate()
                    self.server.obs_sync_status = {"status": "retomando"}
                    try:
                        if getattr(self.server,"release_identity",None) and "scene_map" in data:
                            from .obs_four import SCENES
                            if data["scene_map"]!=SCENES:
                                raise ValueError("Mapa R2 exige as quatro cenas dedicadas. Use Preparar quatro cenas.")
                            status=self.server.obs.status()
                            if not status.get("connected") or not set(SCENES.values()).issubset(status.get("scenes",[])):
                                raise ValueError("Quatro cenas OBS ainda não confirmadas.")
                        previous_url = self.server.obs.config["url"]
                        safe_config = self.server.obs.configure(data)
                        if safe_config["url"] != previous_url or "password" in data:
                            if safe_config["url"] != previous_url and "password" not in data:
                                self.server.obs._password = None
                            self.server.obs_credentials.forget()
                        updated = {**self.server.config, "obs": safe_config}
                        if self.server.config_path:
                            persist_config(self.server.config_path, updated)
                        self.server.config = updated
                        out = ({**self.server.obs.connect(), **self.server.obs_credentials.status()}
                               if path.endswith("/connect") else {"ok": True, "config": safe_config})
                    except Exception:
                        self.server.obs_sync_status = {"status": "falha"}
                        raise
            elif path == "/api/obs/disconnect":
                c = self.server.obs_coordinator
                with c.lock:
                    c.invalidate()
                    self.server.obs_manual_scene = None
                    self.server.obs_sync_status = {"status": "retomando"}
                    try:
                        out = self.server.obs.disconnect()
                        out.update(self.server.obs_credentials.forget())
                        self.server.obs_sync_status = {"status": "desconectado"}
                    except Exception:
                        self.server.obs_sync_status = {"status": "falha"}
                        raise
            elif path == "/api/obs/scene":
                name = data.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Cena inválida")
                c=self.server.obs_coordinator
                with c.lock:
                    from .obs_four import SCENES
                    managed=bool(getattr(self.server,"release_identity",None)) and self.server.obs.config["scene_map"]==SCENES
                    if managed:
                        if self.server.store.setting("hold") and name!=SCENES["emergencia"]:
                            raise ValueError("Pausa de segurança ativa. Desative a emergência antes de trocar a cena.")
                        if name in SCENES.values():
                            phase=next(p for p,n in SCENES.items() if n==name)
                            if phase=="emergencia":
                                self.server.store.set_setting("hold",True)
                                self.server.store.sync_publications()
                            else:
                                self.server.store.set_screen_mode({"espera":"waiting","resultados":"results","encerrada":"closed"}[phase])
                    result = c.manual(name)
                if result != "observed":
                    return self._json(503, {"error": "Cena nao confirmada"})
                out = {"ok": True}
            elif path == "/api/obs/auto":
                c = self.server.obs_coordinator
                with c.lock:
                    if c.resume(c.revision) != "pending":
                        return self._json(409, {"error": "Revisao obsoleta"})
                out = {"ok": True}
            elif path == "/api/sources/poll":
                self.server.poller.poll_once()
                out = {"sources": self.server.poller.status()}
            else:
                return self._json(404, {"error": "Ação não encontrada"})
            if path in {"/api/events/cancel", "/api/observations", "/api/settings", "/api/sources/poll"}:
                self.server.store.sync_publications()
            return self._json(200, out)
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:
            return self._json(503, {"error": str(exc)})


def main(argv=None):
    parser = argparse.ArgumentParser(description=f"Palpites Hoje da Kiara {__version__}")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--isolated-r2", action="store_true")
    parser.add_argument("--offline", action="store_true", help="Diagnóstico local sem consultas externas")
    parser.add_argument("--obs-auto-only", action="store_true", help="Diagnóstico local de OBS sem fontes externas")
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1] / "dados")
    parser.add_argument("--mobile-host", help="IPv4 privado: habilitar servico Mobile operacional, bloqueado por padrao")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("Porta inválida")
    package_root=Path(__file__).resolve().parents[1]
    if (package_root/"PACOTE_ISOLADO_R2.json").is_file() and not args.isolated_r2:
        # The repository contains older tools for regression, but the release
        # folder must never start the legacy server accidentally.
        parser.error("Use o inicializador R2 para executar esta instalação.")
    if args.isolated_r2:
        from .build_identity import PORT, expected, legacy_guards
        if args.port != PORT:
            parser.error("R2 usa a porta exclusiva 8815.")
        root=Path(__file__).resolve().parents[1]
        if args.data.resolve() != (root/"dados").resolve():
            parser.error("R2 não pode usar dados de outra instalação.")
        identity=expected(root,os.environ.get("KIARA_R2_RUN_ID"))
        if (root/"PACOTE_ISOLADO_R2.json").is_file():
            from .build_identity import verify_package
            verify_package(root)
            # Fresh startup never depends on migration or artwork.
        with legacy_guards():
            return _run(args,identity)
    return _run(args,None)


def _run(args,identity):
    config_path = Path(__file__).resolve().parents[1] / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    if not config.get("schedule_initialized") and not config.get("agenda", {}).get("weekly"):
        config["agenda"] = reference_agenda()
        config["schedule_initialized"] = True
        config["schedule_revision"] = 2
        config["schedule_source"] = "Horários de referência Rio/Look; revise mudanças oficiais no painel"
        persist_config(config_path, config)
    else:
        config, changed = upgrade_reference_agenda(config)
        if changed:
            persist_config(config_path, config)
    config, changed_sources = upgrade_default_sources(config)
    if changed_sources:
        persist_config(config_path, config)
    new_database = not (args.data / "kiara.sqlite3").exists()
    store = Store(args.data / "kiara.sqlite3")
    if identity and new_database:
        store.set_setting("hold",True)
        store.set_setting("publishing",False)
    try:
        server = KiaraServer(("127.0.0.1", args.port), store, config, config_path)
    except Exception:
        store.close()
        raise
    server.release_identity=identity
    try:
        if args.mobile_host:
            server.mobile_admin.start(args.mobile_host)
        if identity and (not args.offline or args.obs_auto_only):
            server.obs_auto.start()
        if not args.offline:
            server.start_poller()
        elif identity and args.obs_auto_only:
            threading.Thread(target=server._sync_scenes,daemon=True,name="kiara-obs-offline-sync").start()
        print(f"Palpites Hoje da Kiara {__version__}: http://127.0.0.1:{args.port}/painel")
        print(f"Fonte OBS (1920x1080): http://127.0.0.1:{args.port}/live")
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        finally:
            store.close()


if __name__ == "__main__":
    main()
