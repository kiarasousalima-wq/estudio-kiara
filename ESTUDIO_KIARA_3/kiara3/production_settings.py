"""Configurações de produção e biblioteca local de áudio, sem dependências externas."""
from __future__ import annotations

import base64
import binascii
import copy
import json
import math
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_MUSIC_BYTES = 20 * 1024 * 1024
MUSIC_ID = re.compile(r"^[a-f0-9]{32}\.(?:mp3|wav|ogg)$")
DEFAULTS = {
    "layout": {"theme": "neon", "fontScale": 1.0, "glow": 1.0,
               "mascot": {"visible": True, "x": 0, "y": 0},
               "ranking": {"visible": True}, "ticker": {"visible": True}},
    "audio": {"enabled": False, "track": "", "volume": 0.25,
              "loop": True, "effects": True, "effectsVolume": 0.45},
}


def _merge(base, patch):
    for key, value in patch.items():
        if key not in base:
            raise ValueError("Configuração de produção desconhecida: " + str(key))
        if isinstance(base[key], dict):
            if not isinstance(value, dict):
                raise ValueError("Configuração de produção inválida")
            _merge(base[key], value)
        else:
            base[key] = value


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and math.isfinite(value)


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Envie um objeto de configurações")
    result = copy.deepcopy(DEFAULTS)
    _merge(result, data)
    layout, audio = result["layout"], result["audio"]
    if layout["theme"] not in ("neon", "glass"):
        raise ValueError("Escolha o tema Neon ou Vidro")
    for value, low, high in ((layout["fontScale"], .8, 1.3), (layout["glow"], 0, 1),
                             (layout["mascot"]["x"], -20, 80), (layout["mascot"]["y"], -30, 30),
                             (audio["volume"], 0, 1), (audio["effectsVolume"], 0, 1)):
        if not _number(value, low, high):
            raise ValueError("Valor de produção fora do intervalo permitido")
    flags = [layout[part]["visible"] for part in ("mascot", "ranking", "ticker")]
    flags += [audio[key] for key in ("enabled", "loop", "effects")]
    if any(type(flag) is not bool for flag in flags):
        raise ValueError("Use verdadeiro ou falso nas opções de produção")
    if not isinstance(audio["track"], str) or (audio["track"] and not MUSIC_ID.fullmatch(audio["track"])):
        raise ValueError("Música inválida")
    return result


class ProductionSettings:
    def __init__(self, data_dir):
        self.root = Path(data_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "production.json"
        self.music_dir = self.root / "music"
        self.music_dir.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.last_recovery = None

    def _atomic(self, path, raw):
        fd, temporary = tempfile.mkstemp(prefix="production-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def read(self):
        with self.lock:
            if not self.path.exists():
                return copy.deepcopy(DEFAULTS)
            try:
                return validate(json.loads(self.path.read_text("utf-8")))
            except (ValueError, TypeError, RecursionError):
                # Retain the original bytes for recovery; filesystem errors still surface.
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
                backup = self.root / f"production.invalid.{stamp}.{uuid.uuid4().hex[:8]}.json"
                os.replace(self.path, backup)
                restored = copy.deepcopy(DEFAULTS)
                self._atomic(self.path, (json.dumps(restored, ensure_ascii=False, indent=2) + "\n").encode())
                self.last_recovery = backup.name
                return restored

    def write(self, data):
        with self.lock:
            if not isinstance(data, dict):
                raise ValueError("Envie um objeto de configurações")
            settings = self.read()
            _merge(settings, data)
            settings = validate(settings)
            if settings["audio"]["track"]:
                self.music_path(settings["audio"]["track"])
            if settings["audio"]["enabled"] and not settings["audio"]["track"]:
                raise ValueError("Importe e escolha uma música antes de ativá-la")
            self._atomic(self.path, (json.dumps(settings, ensure_ascii=False, indent=2) + "\n").encode())
            return settings

    def music_path(self, music_id):
        if not isinstance(music_id, str) or not MUSIC_ID.fullmatch(music_id):
            raise ValueError("Música não encontrada")
        path = self.music_dir / music_id
        if path.is_symlink() or not path.is_file() or path.resolve().parent != self.music_dir.resolve():
            raise ValueError("Música não encontrada")
        return path

    def _catalog(self):
        path = self.music_dir / "catalog.json"
        return json.loads(path.read_text("utf-8")) if path.exists() else []

    def music_list(self):
        with self.lock:
            items = []
            for item in self._catalog():
                try:
                    self.music_path(item["id"])
                except (ValueError, KeyError):
                    continue
                items.append(item)
            return {"items": items}

    def import_music(self, name, payload):
        if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 120 or
                any(char in name for char in ("/", "\\", "\0"))):
            raise ValueError("Nome de música inválido")
        suffix = Path(name).suffix.lower()
        if suffix not in (".mp3", ".wav", ".ogg"):
            raise ValueError("Escolha MP3, WAV ou OGG")
        if not isinstance(payload, str) or len(payload) > ((MAX_MUSIC_BYTES + 2) // 3) * 4:
            raise ValueError("A música deve ter até 20 MiB")
        try:
            raw = base64.b64decode(payload, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Áudio em base64 inválido") from exc
        if not raw or len(raw) > MAX_MUSIC_BYTES:
            raise ValueError("A música deve ter entre 1 byte e 20 MiB")
        signatures = {
            ".wav": len(raw) >= 44 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE",
            ".ogg": len(raw) >= 27 and raw[:4] == b"OggS",
            ".mp3": len(raw) >= 10 and (raw[:3] == b"ID3" or
                      (raw[0] == 255 and raw[1] & 0xe0 == 0xe0 and raw[1] & 6 != 0 and raw[2] & 0xf0 not in (0, 0xf0))),
        }
        if not signatures[suffix]:
            raise ValueError("O conteúdo do áudio não corresponde ao formato escolhido")
        with self.lock:
            music_id = uuid.uuid4().hex + suffix
            item = {"id": music_id, "name": name.strip(), "url": "/media/music/" + music_id, "size": len(raw)}
            self._atomic(self.music_dir / music_id, raw)
            try:
                catalog = self._catalog() + [item]
                self._atomic(self.music_dir / "catalog.json", json.dumps(catalog, ensure_ascii=False).encode())
            except Exception:
                (self.music_dir / music_id).unlink(missing_ok=True)
                raise
            return item
