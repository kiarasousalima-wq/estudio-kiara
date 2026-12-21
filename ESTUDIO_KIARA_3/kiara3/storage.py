"""Persistência transacional e trilha de auditoria."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from .core import ANIMALS, GAMES, TZ, animal, normalize_prizes, parse_time, presentation, reconcile


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.control_revision = 0  # Process-local; never changes the database schema.
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._top5_cache = {}
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY, game TEXT NOT NULL, draw_at TEXT NOT NULL,
                label TEXT NOT NULL, created_at TEXT NOT NULL,
                confirmed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS observations (
                event_id TEXT NOT NULL REFERENCES events(id),
                source_id TEXT NOT NULL, method TEXT NOT NULL,
                prizes TEXT NOT NULL, observed_at TEXT NOT NULL,
                PRIMARY KEY (event_id, source_id)
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,
                action TEXT NOT NULL, detail TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS publications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL REFERENCES events(id),
                at TEXT NOT NULL, action TEXT NOT NULL, prizes TEXT,
                sources TEXT NOT NULL, reason TEXT, confirmed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS publication_latest (
                event_id TEXT PRIMARY KEY REFERENCES events(id),
                at TEXT NOT NULL, action TEXT NOT NULL, prizes TEXT
            );
            CREATE TABLE IF NOT EXISTS provisional_prizes (
                event_id TEXT NOT NULL REFERENCES events(id),
                position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 7),
                value TEXT NOT NULL, source TEXT NOT NULL, entered_at TEXT NOT NULL,
                PRIMARY KEY (event_id, position)
            );
        """)
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(events)")}
        if "canceled_at" not in columns:
            self.db.execute("ALTER TABLE events ADD COLUMN canceled_at TEXT")
        if "cancel_reason" not in columns:
            self.db.execute("ALTER TABLE events ADD COLUMN cancel_reason TEXT")
        if "origin" not in columns:
            self.db.execute("ALTER TABLE events ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual'")
        pub_columns = {row[1] for row in self.db.execute("PRAGMA table_info(publications)")}
        if "confirmed_at" not in pub_columns:
            self.db.execute("ALTER TABLE publications ADD COLUMN confirmed_at TEXT")
        self.db.execute("PRAGMA foreign_keys=ON")
        for key in ("publishing", "hold"):
            self.db.execute("INSERT OR IGNORE INTO settings VALUES (?, 'false')", (key,))
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('focus_game', 'auto')")
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('screen_mode', 'auto')")
        self.db.commit()

    def _now(self):
        return datetime.now(TZ).isoformat(timespec="seconds")

    def _audit(self, action, detail, at=None):
        self.db.execute("INSERT INTO audit(at,action,detail) VALUES (?,?,?)",
                        (at or self._now(), action, json.dumps(detail, ensure_ascii=False)))

    def setting(self, key):
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return bool(row and row[0] == "true")

    def set_setting(self, key, value):
        if key not in {"publishing", "hold"} or not isinstance(value, bool):
            raise ValueError("Configuração inválida")
        with self.lock, self.db:
            self.control_revision += 1
            self.db.execute("UPDATE settings SET value=? WHERE key=?",
                            ("true" if value else "false", key))
            self._audit("configuracao", {"key": key, "value": value})

    def load_external_ranking_history(self, game):
        """Internal historical cache, stored with the existing SQLite backup."""
        if game not in GAMES:
            raise ValueError("Modalidade desconhecida")
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key=?",
                                  ("external_ranking_history_v1:" + game,)).fetchone()
        if row is None:
            return None
        raw = row[0]
        if not isinstance(raw, str) or len(raw) > 16384:
            raise ValueError("Histórico externo inválido")
        return json.loads(raw)

    def save_external_ranking_history(self, game, snapshot):
        if game not in GAMES or not isinstance(snapshot, dict):
            raise ValueError("Histórico externo inválido")
        raw = json.dumps(snapshot, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(raw) > 16384:
            raise ValueError("Histórico externo acima do limite")
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)",
                            ("external_ranking_history_v1:" + game, raw))

    def focus_game(self):
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key='focus_game'").fetchone()
            return row[0] if row and row[0] in {"auto", *GAMES} else "auto"

    def set_focus_game(self, game):
        if game not in {"auto", *GAMES}:
            raise ValueError("Escolha Automático, Rio, Look ou Federal")
        with self.lock, self.db:
            self.control_revision += 1
            self.db.execute("UPDATE settings SET value=? WHERE key='focus_game'", (game,))
            self._audit("foco_transmissao", {"game": game})

    def screen_mode(self):
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key='screen_mode'").fetchone()
            return row[0] if row and row[0] in {"auto", "waiting", "results", "closed"} else "auto"

    def set_screen_mode(self, mode):
        if mode not in {"auto", "waiting", "results", "closed"}:
            raise ValueError("Escolha Automático, Esperar, Resultados ou Encerrada")
        with self.lock, self.db:
            self.control_revision += 1
            self.db.execute("UPDATE settings SET value=? WHERE key='screen_mode'", (mode,))
            self._audit("tela_transmissao", {"mode": mode})

    def add_event(self, game, draw_at, label):
        if game not in GAMES:
            raise ValueError("Modalidade desconhecida")
        draw = parse_time(draw_at).isoformat(timespec="seconds")
        label = str(label or "").strip()
        if not 1 <= len(label) <= 80:
            raise ValueError("A identificação deve ter entre 1 e 80 caracteres")
        event_id = uuid.uuid4().hex[:12]
        with self.lock, self.db:
            self.db.execute("INSERT INTO events(id,game,draw_at,label,created_at,confirmed_at,origin) "
                            "VALUES (?,?,?,?,?,NULL,'manual')",
                            (event_id, game, draw, label, self._now()))
            self._audit("evento_criado", {"id": event_id, "game": game, "draw_at": draw})
        return event_id

    def sync_calendar(self, desired, start, days=10):
        """Materializa datas futuras; preserva cancelamentos feitos pelo operador."""
        from datetime import date, timedelta

        if not isinstance(start, date):
            raise ValueError("Data inicial inválida")
        end = start + timedelta(days=days)
        desired_ids = {row["id"] for row in desired}
        with self.lock, self.db:
            for row in desired:
                existing = self.db.execute("SELECT id, origin, cancel_reason, label FROM events WHERE game=? AND draw_at=?",
                                           (row["game"], row["draw_at"])).fetchone()
                if existing and existing["origin"] == "manual":
                    continue
                if not existing:
                    self.db.execute("INSERT INTO events(id,game,draw_at,label,created_at,origin) "
                                    "VALUES (?,?,?,?,?,'agenda')",
                                    (row["id"], row["game"], row["draw_at"], row["label"], self._now()))
                    self._audit("agenda_criou", {"event_id": row["id"], "draw_at": row["draw_at"]})
                elif existing["cancel_reason"] == "Removida da agenda":
                    self.db.execute("UPDATE events SET canceled_at=NULL, cancel_reason=NULL WHERE id=?",
                                    (existing["id"],))
                    self._top5_cache.pop(row["game"], None)
                    self._audit("agenda_reativou", {"event_id": existing["id"]})
                if existing and existing["origin"] == "agenda" and existing["label"] != row["label"]:
                    self.db.execute("UPDATE events SET label=? WHERE id=?", (row["label"], existing["id"]))
                    self._audit("agenda_renomeou", {"event_id": existing["id"], "label": row["label"]})
            rows = self.db.execute("SELECT id, game, draw_at, canceled_at FROM events WHERE origin='agenda'").fetchall()
            for row in rows:
                day = parse_time(row["draw_at"]).date()
                if start <= day < end and row["id"] not in desired_ids and not row["canceled_at"]:
                    self.db.execute("UPDATE events SET canceled_at=?, cancel_reason='Removida da agenda' WHERE id=?",
                                    (self._now(), row["id"]))
                    self._top5_cache.pop(row["game"], None)
                    self._audit("agenda_removeu", {"event_id": row["id"]})

    def set_event_canceled(self, event_id, canceled, reason=""):
        if not isinstance(canceled, bool):
            raise ValueError("Situação de cancelamento inválida")
        reason = str(reason or "").strip()
        if canceled and not 3 <= len(reason) <= 180:
            raise ValueError("Informe o motivo do cancelamento (3 a 180 caracteres)")
        with self.lock, self.db:
            row = self.db.execute("SELECT id, game FROM events WHERE id=?", (event_id,)).fetchone()
            if not row:
                raise ValueError("Extração não encontrada")
            self.db.execute("UPDATE events SET canceled_at=?, cancel_reason=? WHERE id=?",
                            (self._now() if canceled else None, reason if canceled else None, event_id))
            self._top5_cache.pop(row["game"], None)
            self._audit("evento_cancelado" if canceled else "evento_reativado",
                        {"event_id": event_id, "reason": reason})

    def add_observation(self, event_id, source_id, method, values):
        if not isinstance(source_id, str):
            raise ValueError("Identifique a origem do resultado")
        source_id = source_id.strip().lower()
        if not 2 <= len(source_id) <= 64 or not all(c.isalnum() or c in "-_." for c in source_id):
            raise ValueError("Identifique a origem sem espaços, com 2 a 64 caracteres")
        if method not in ("manual", "automatico"):
            raise ValueError("Método inválido")
        with self.lock, self.db:
            row = self.db.execute("SELECT game, confirmed_at, canceled_at FROM events WHERE id=?", (event_id,)).fetchone()
            if not row:
                raise ValueError("Extração não encontrada")
            if row["canceled_at"]:
                raise ValueError("Extração cancelada; reative antes de registrar resultados")
            prizes = normalize_prizes(row["game"], values)
            previous = self.db.execute("SELECT method, prizes FROM observations WHERE event_id=? AND source_id=?",
                                       (event_id, source_id)).fetchone()
            if previous and previous["method"] == method and json.loads(previous["prizes"]) == list(prizes):
                return reconcile(self._observations(event_id))
            before_verification = reconcile(self._observations(event_id))
            self.db.execute("INSERT INTO observations VALUES (?,?,?,?,?) ON CONFLICT(event_id,source_id) "
                            "DO UPDATE SET method=excluded.method, prizes=excluded.prizes, observed_at=excluded.observed_at",
                            (event_id, source_id, method, json.dumps(prizes), self._now()))
            observations = self._observations(event_id)
            verification = reconcile(observations)
            if verification["status"].startswith("confirmado"):
                if before_verification["prizes"] != verification["prizes"]:
                    provisional = self._provisional(event_id, row["game"])
                    corrections = [{"position": i + 1, "before": item["value"],
                                    "after": verification["prizes"][i]}
                                   for i, item in enumerate(provisional[:len(verification["prizes"])])
                                   if item and item["value"] != verification["prizes"][i]]
                    if corrections:
                        self._audit("provisorio_corrigido_pelas_fontes",
                                    {"event_id": event_id, "corrections": corrections})
                self.db.execute("UPDATE events SET confirmed_at=COALESCE(confirmed_at, ?) WHERE id=?",
                                (self._now(), event_id))
            else:
                self.db.execute("UPDATE events SET confirmed_at=NULL WHERE id=?", (event_id,))
            self._audit("observacao", {"event_id": event_id, "source": source_id,
                                        "method": method, "prizes": prizes,
                                        "status": verification["status"]})
            self._top5_cache.pop(row["game"], None)
        return verification

    def add_provisional(self, event_id, position, value, source):
        """Registra um prêmio anunciado; nunca equivale à confirmação das fontes."""
        if type(position) is not int or not 1 <= position <= 7:
            raise ValueError("Escolha uma posição de 1º a 7º prêmio")
        if not isinstance(source, str) or not 3 <= len(source.strip()) <= 120:
            raise ValueError("Identifique a origem do anúncio")
        source = source.strip()
        with self.lock, self.db:
            row = self.db.execute("SELECT game, draw_at, canceled_at, confirmed_at FROM events WHERE id=?",
                                  (event_id,)).fetchone()
            if not row:
                raise ValueError("Extração não encontrada")
            if position > (5 if row["game"] == "federal" else 7):
                raise ValueError("A Federal usa até cinco posições; Rio/Look até sete")
            if row["canceled_at"]:
                raise ValueError("Extração cancelada")
            verified = reconcile(self._observations(event_id))
            if position <= len(verified["prizes"] or []):
                raise ValueError("Resultado já confirmado; use a conferência das fontes")
            now = datetime.now(TZ)
            draw = parse_time(row["draw_at"])
            if not draw - timedelta(minutes=10) <= now < draw + timedelta(minutes=90):
                raise ValueError("Prêmio provisório fora da janela da extração")
            candidate = ["000000" if row["game"] == "federal" else "0000"] * max(5, position)
            candidate[position - 1] = value
            prize = normalize_prizes(row["game"], candidate)[position - 1]
            previous = self.db.execute("SELECT value, source FROM provisional_prizes "
                                       "WHERE event_id=? AND position=?", (event_id, position)).fetchone()
            if previous and previous["value"] == prize and previous["source"] == source:
                return {"position": position, "value": prize, "source": source}
            stamp = self._now()
            self.db.execute("INSERT INTO provisional_prizes VALUES (?,?,?,?,?) "
                            "ON CONFLICT(event_id,position) DO UPDATE SET value=excluded.value, "
                            "source=excluded.source, entered_at=excluded.entered_at",
                            (event_id, position, prize, source, stamp))
            self._audit("premio_provisorio", {"event_id": event_id, "position": position,
                                               "value": prize, "source": source,
                                               "previous": previous["value"] if previous else None}, stamp)
            return {"position": position, "value": prize, "source": source, "entered_at": stamp}

    def _provisional(self, event_id, game):
        items = [None] * (5 if game == "federal" else 7)
        for row in self.db.execute("SELECT position, value, source, entered_at FROM provisional_prizes "
                                   "WHERE event_id=? ORDER BY position", (event_id,)):
            items[row["position"] - 1] = dict(row)
        return items

    def clear_provisional(self, event_id, position):
        if type(position) is not int or not 1 <= position <= 7:
            raise ValueError("Escolha uma posição de 1º a 7º prêmio")
        with self.lock, self.db:
            event = self.db.execute("SELECT confirmed_at FROM events WHERE id=?", (event_id,)).fetchone()
            if not event:
                raise ValueError("Extração não encontrada")
            verified = reconcile(self._observations(event_id))
            if position <= len(verified["prizes"] or []):
                raise ValueError("Resultado já confirmado; preserve o histórico da correção")
            previous = self.db.execute("SELECT value, source FROM provisional_prizes "
                                       "WHERE event_id=? AND position=?", (event_id, position)).fetchone()
            if previous:
                self.db.execute("DELETE FROM provisional_prizes WHERE event_id=? AND position=?",
                                (event_id, position))
                self._audit("premio_provisorio_retirado", {"event_id": event_id,
                            "position": position, "value": previous["value"], "source": previous["source"]})
            return {"removed": bool(previous)}

    def _observations(self, event_id):
        rows = self.db.execute("SELECT * FROM observations WHERE event_id=? ORDER BY source_id", (event_id,))
        return [{**dict(row), "prizes": json.loads(row["prizes"])} for row in rows]

    def events(self, limit=100):
        with self.lock:
            sql = "SELECT * FROM events ORDER BY draw_at DESC"
            rows = self.db.execute(sql + (" LIMIT ?" if limit is not None else ""),
                                   (limit,) if limit is not None else ()).fetchall()
            publications = {r["event_id"]: dict(r) for r in self.db.execute("SELECT * FROM publication_latest")}
            out = []
            for row in rows:
                item = dict(row)
                item["verification"] = reconcile(self._observations(item["id"]))
                item["provisional"] = self._provisional(item["id"], item["game"])
                confirmed = item["verification"]["prizes"]
                item["provisional_corrections"] = (
                    [{"position": i + 1, "before": provisional["value"], "after": confirmed[i]}
                     for i, provisional in enumerate(item["provisional"][:len(confirmed or [])])
                     if provisional and provisional["value"] != confirmed[i]] if confirmed else [])
                latest = publications.get(item["id"])
                item["publication"] = ({"action": latest["action"], "at": latest["at"],
                                        "ever_published": True} if latest else None)
                out.append(item)
            return out

    def _record_publication(self, event, action, at, reason=None):
        verification = event["verification"]
        prizes = verification["prizes"] if action in {"publicado", "republicado", "corrigido"} else None
        encoded = json.dumps(prizes) if prizes is not None else None
        self.db.execute("INSERT INTO publications(event_id,at,action,prizes,sources,reason,confirmed_at) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (event["id"], at, action, encoded,
                         json.dumps(verification["sources"], ensure_ascii=False), reason,
                         event["confirmed_at"]))
        self.db.execute("INSERT INTO publication_latest(event_id,at,action,prizes) VALUES (?,?,?,?) "
                        "ON CONFLICT(event_id) DO UPDATE SET at=excluded.at, action=excluded.action, prizes=excluded.prizes",
                        (event["id"], at, action, encoded))
        self._audit("publicacao_" + action,
                    {"event_id": event["id"], "game": event["game"],
                     "draw_at": event["draw_at"], "prizes": prizes,
                     "sources": verification["sources"], "reason": reason}, at=at)

    def sync_publications(self, now=None):
        """Registra o que a saída da live pode exibir; nunca publica números pendentes."""
        now = (now or datetime.now(TZ)).astimezone(TZ)
        stamp = now.isoformat(timespec="seconds")
        with self.lock, self.db:
            events = self.events(limit=None)
            publishing, hold = self.setting("publishing"), self.setting("hold")
            shown = {e["id"] for e in presentation(events, now, publishing, hold)["events"]
                     if e["display"] == "resultado"}
            latest = {r["event_id"]: dict(r) for r in self.db.execute("SELECT * FROM publication_latest")}
            for event in events:
                previous = latest.get(event["id"])
                visible = event["id"] in shown
                if visible:
                    prizes = event["verification"]["prizes"]
                    if not previous:
                        self._record_publication(event, "publicado", stamp)
                    elif previous["action"] not in {"publicado", "republicado", "corrigido"}:
                        self._record_publication(event, "republicado", stamp)
                    elif json.loads(previous["prizes"]) != prizes:
                        self._record_publication(event, "corrigido", stamp, "números alterados após conferência")
                elif previous and previous["action"] in {"publicado", "republicado", "corrigido"}:
                    if event["canceled_at"]:
                        reason = "extração cancelada"
                    elif event["verification"]["status"] == "conflito":
                        reason = "conflito entre fontes"
                    elif hold:
                        reason = "pausa de emergência"
                    elif not publishing:
                        reason = "publicação desligada"
                    else:
                        reason = "janela de exibição encerrada"
                    action = "encerrado" if reason == "janela de exibição encerrada" else "retirado"
                    self._record_publication(event, action, stamp, reason)

    def publications(self, limit=80):
        with self.lock:
            rows = self.db.execute("SELECT * FROM publications ORDER BY id DESC LIMIT ?", (min(int(limit), 200),))
            return [{**dict(r), "prizes": json.loads(r["prizes"]) if r["prizes"] else None,
                     "sources": json.loads(r["sources"])} for r in rows]

    def metrics(self):
        with self.lock:
            rows = self.db.execute("SELECT p.action, p.at, p.confirmed_at, e.draw_at "
                                   "FROM publications p JOIN events e ON e.id=p.event_id").fetchall()
            latencies = [max(0, (parse_time(r["at"]) - parse_time(r["confirmed_at"])).total_seconds())
                         for r in rows if r["action"] in {"publicado", "republicado"} and r["confirmed_at"]]
            draw_to_screen = [max(0, (parse_time(r["at"]) - parse_time(r["draw_at"])).total_seconds())
                              for r in rows if r["action"] == "publicado"]
            return {"publications": sum(r["action"] in {"publicado", "republicado"} for r in rows),
                    "corrections": sum(r["action"] == "corrigido" for r in rows),
                    "withdrawals": sum(r["action"] == "retirado" for r in rows),
                    "internal_latency_seconds_avg": round(sum(latencies) / len(latencies), 2) if latencies else None,
                    "internal_latency_seconds_max": max(latencies) if latencies else None,
                    "draw_to_local_release_seconds_avg": round(sum(draw_to_screen) / len(draw_to_screen), 2) if draw_to_screen else None,
                    "draw_to_local_release_seconds_max": max(draw_to_screen) if draw_to_screen else None,
                    "note": "Medições do registro local; não medem quando a fonte publicou nem a latência do OBS ou YouTube."}

    def audit(self, limit=80):
        with self.lock:
            rows = self.db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(int(limit), 200),))
            return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    def record_source_status(self, source_id, status, detail=None, event_id=None):
        with self.lock, self.db:
            self._audit("fonte_" + status, {"source": source_id, "event_id": event_id,
                                            "detail": detail})

    def top5(self, game):
        if game not in GAMES:
            raise ValueError("Modalidade desconhecida")
        with self.lock:
            if game in self._top5_cache:
                return self._top5_cache[game]
            rows = self.db.execute("SELECT id FROM events WHERE game=? AND confirmed_at IS NOT NULL AND canceled_at IS NULL "
                                   "ORDER BY draw_at DESC LIMIT 500", (game,)).fetchall()
            groups = []
            for row in rows:
                v = reconcile(self._observations(row["id"]))
                if v["prizes"]:
                    groups.append(animal(v["prizes"][0])["group"])
            if len(groups) < 25:
                result = {"status": "base_insuficiente", "draws": len(groups), "items": []}
                self._top5_cache[game] = result
                return result
            delays = []
            for group in range(1, 26):
                delay = groups.index(group) if group in groups else len(groups)
                delays.append({"group": group, "name": ANIMALS[group - 1], "draws": delay,
                               "at_least": group not in groups})
            delays.sort(key=lambda item: (-item["draws"], item["group"]))
            result = {"status": "historico_local", "draws": len(groups), "items": delays[:5]}
            self._top5_cache[game] = result
            return result

    def close(self):
        with self.lock:
            self.db.close()
