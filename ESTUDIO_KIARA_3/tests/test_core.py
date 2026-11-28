import tempfile
import sqlite3
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from kiara3.core import TZ, animal, normalize_prizes, on_air, presentation, reconcile
from kiara3.sources import validate_sources
from kiara3.storage import Store


class CoreTests(unittest.TestCase):
    def test_prize_format_and_groups(self):
        self.assertEqual(normalize_prizes("rio", ["0000"] * 5), ("0000",) * 5)
        self.assertEqual(animal("0000")["group"], 25)
        self.assertEqual(animal("0001")["name"], "Avestruz")
        with self.assertRaises(ValueError):
            normalize_prizes("look", ["123"] * 5)
        with self.assertRaises(ValueError):
            normalize_prizes("federal", ["1234"] * 5)
        self.assertEqual(normalize_prizes("federal", ["081944"] * 5), ("081944",) * 5)
        with self.assertRaises(ValueError):
            normalize_prizes("federal", ["81944"] * 5)

    def test_reconcile_blocks_conflict(self):
        a = {"source_id": "a", "method": "manual", "prizes": ["1234"] * 5}
        b = {"source_id": "b", "method": "manual", "prizes": ["1234"] * 5}
        self.assertEqual(reconcile([a])["status"], "pendente")
        self.assertEqual(reconcile([a, b])["status"], "confirmado_manual")
        self.assertEqual(reconcile([a, {**b, "prizes": ["9999"] * 5}])["status"], "conflito")

    def test_timing_and_emergency(self):
        draw = datetime(2026, 11, 26, 14, 20, tzinfo=TZ)
        event = {"game": "rio", "draw_at": draw.isoformat(), "confirmed_at": None,
                 "verification": {"status": "aguardando", "prizes": None}}
        self.assertEqual(presentation([event], draw-timedelta(minutes=11), True, False)["events"], [])
        self.assertEqual(len(presentation([event], draw-timedelta(minutes=10), True, False)["events"]), 1)
        self.assertEqual(presentation([event], draw+timedelta(minutes=30), True, False)["events"][0]["display"], "atrasado")
        self.assertEqual(presentation([event], draw+timedelta(minutes=90), True, False)["events"], [])
        self.assertEqual(presentation([event], draw, True, True)["phase"], "emergencia")
        confirmed = {**event, "confirmed_at": (draw+timedelta(minutes=5)).isoformat(),
                     "verification": {"status": "confirmado_manual", "prizes": ["1234"]*5}}
        self.assertEqual(presentation([confirmed], draw+timedelta(minutes=24), True, False)["phase"], "resultados")
        self.assertEqual(presentation([confirmed], draw+timedelta(minutes=25), True, False)["events"], [])
        self.assertEqual(presentation([confirmed], draw+timedelta(minutes=10), False, False)["phase"], "espera")
        self.assertEqual(presentation([confirmed], draw+timedelta(minutes=10), False, False)["events"][0]["display"],
                         "publicacao_desligada")

    def test_source_independence(self):
        with self.assertRaises(ValueError):
            validate_sources([{"id": "a", "url": "https://one.example/a"},
                              {"id": "b", "url": "https://one.example/b"}])


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "data.sqlite3")
        self.now = datetime.now(TZ)
        self.event = self.store.add_event("rio", self.now.isoformat(), "PT 14h20")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_two_sources_and_conflict_revoke(self):
        prizes = ["1234", "5678", "9012", "3456", "7890"]
        self.assertEqual(self.store.add_observation(self.event, "bichocerto", "manual", prizes)["status"], "pendente")
        self.assertFalse(self.store.events()[0]["confirmed_at"])
        self.assertEqual(self.store.add_observation(self.event, "bicholoterias", "manual", prizes)["status"], "confirmado_manual")
        first_at = self.store.events()[0]["confirmed_at"]
        self.assertEqual(self.store.add_observation(self.event, "bicholoterias", "manual", prizes)["status"], "confirmado_manual")
        self.assertEqual(self.store.events()[0]["confirmed_at"], first_at)
        other = ["9999"] * 5
        self.assertEqual(self.store.add_observation(self.event, "bicholoterias", "manual", other)["status"], "conflito")
        self.assertIsNone(self.store.events()[0]["confirmed_at"])
        self.assertIsNone(self.store.events()[0]["verification"]["prizes"])

    def test_publishing_off_by_default_and_audit(self):
        self.assertFalse(self.store.setting("publishing"))
        self.store.set_setting("hold", True)
        self.assertTrue(self.store.setting("hold"))
        self.assertEqual(self.store.audit()[0]["action"], "configuracao")

    def test_federal_format(self):
        event = self.store.add_event("federal", self.now.isoformat(), "Concurso 123")
        with self.assertRaises(ValueError):
            self.store.add_observation(event, "site-a", "manual", ["1234"]*5)
        self.assertEqual(self.store.add_observation(event, "site-a", "manual", ["081944"]*5)["status"], "pendente")

    def test_top5_requires_local_history(self):
        self.assertEqual(self.store.top5("rio")["status"], "base_insuficiente")
        for index in range(25):
            event = self.store.add_event("look", (self.now-timedelta(minutes=index)).isoformat(), f"PT {index}")
            prizes = [f"{index+1:04d}"] * 5
            self.store.add_observation(event, "site-a", "manual", prizes)
            self.store.add_observation(event, "site-b", "manual", prizes)
        top = self.store.top5("look")
        self.assertEqual(top["status"], "historico_local")
        self.assertEqual(top["draws"], 25)
        self.assertEqual(len(top["items"]), 5)

    def test_publication_is_logged_and_retracted_on_conflict(self):
        prizes = ["1234", "5678", "9012", "3456", "7890"]
        self.store.set_setting("publishing", True)
        self.store.add_observation(self.event, "bichocerto", "manual", prizes)
        self.store.add_observation(self.event, "bicholoterias", "manual", prizes)
        self.store.sync_publications()
        self.assertEqual(self.store.publications()[0]["action"], "publicado")
        self.store.add_observation(self.event, "bicholoterias", "manual", ["9999"] * 5)
        self.store.sync_publications()
        self.assertEqual(self.store.publications()[0]["action"], "retirado")
        self.assertEqual(self.store.publications()[0]["reason"], "conflito entre fontes")
        self.assertIsNone(self.store.events()[0]["verification"]["prizes"])
        self.store.add_observation(self.event, "bicholoterias", "manual", prizes)
        self.store.sync_publications()
        self.assertEqual(self.store.publications()[0]["action"], "republicado")
        self.store.set_setting("hold", True)
        self.store.sync_publications()
        self.assertEqual(self.store.publications()[0]["reason"], "pausa de emergência")
        metrics = self.store.metrics()
        self.assertEqual(metrics["publications"], 2)
        self.assertEqual(metrics["withdrawals"], 2)
        self.assertIsNotNone(metrics["internal_latency_seconds_avg"])
        self.assertIsNotNone(metrics["draw_to_local_release_seconds_avg"])

    def test_cancelled_event_blocks_observation(self):
        self.store.set_event_canceled(self.event, True, "Extração suspensa pela banca")
        with self.assertRaises(ValueError):
            self.store.add_observation(self.event, "site-a", "manual", ["1234"] * 5)
        shown = presentation(self.store.events(), self.now, True, False)["events"]
        self.assertEqual(shown[0]["display"], "cancelado")
        self.store.set_event_canceled(self.event, False)
        self.assertIsNone(self.store.events()[0]["canceled_at"])

    def test_progressive_result_is_provisional_until_sources_agree(self):
        self.store.set_setting("publishing", True)
        self.store.add_provisional(self.event, 1, "2588", "YouTube: narração")
        self.store.add_provisional(self.event, 2, "0001", "YouTube: narração")
        event = next(e for e in self.store.events() if e["id"] == self.event)
        self.assertEqual(event["provisional"][0]["value"], "2588")
        self.assertIsNone(event["provisional"][2])
        shown = presentation([event], self.now, True, False)
        self.assertEqual(shown["events"][0]["display"], "provisorio")
        self.assertEqual(shown["phase"], "resultados")
        self.assertEqual(presentation([event], self.now, False, False)["events"][0]["display"],
                         "publicacao_desligada")
        self.assertEqual(presentation([event], self.now, True, True)["phase"], "emergencia")

        correct = ["2588", "0002", "4567", "9000", "0192"]
        self.store.add_observation(self.event, "site-a", "automatico", correct)
        self.store.add_observation(self.event, "site-b", "automatico", correct)
        event = next(e for e in self.store.events() if e["id"] == self.event)
        self.assertEqual(presentation([event], self.now, True, False)["events"][0]["display"], "resultado")
        self.assertEqual(event["provisional_corrections"], [{"position": 2, "before": "0001", "after": "0002"}])
        self.assertEqual(event["verification"]["prizes"], correct)

    def test_provisional_input_validates_position_digits_and_window(self):
        for position, value in ((0, "1234"), (8, "1234"), (1, "123"), (1, "12a4")):
            with self.assertRaises(ValueError):
                self.store.add_provisional(self.event, position, value, "Transmissão")
        future = self.store.add_event("rio", (self.now + timedelta(hours=2)).isoformat(), "Futura")
        with self.assertRaises(ValueError):
            self.store.add_provisional(future, 1, "1234", "Transmissão")
        self.store.set_event_canceled(self.event, True, "Cancelada para teste")
        with self.assertRaises(ValueError):
            self.store.add_provisional(self.event, 1, "1234", "Transmissão")

    def test_source_conflict_hides_provisional_numbers(self):
        self.store.set_setting("publishing", True)
        self.store.add_provisional(self.event, 1, "2588", "Canal acompanhado")
        self.store.add_observation(self.event, "site-a", "automatico", ["2588"] * 5)
        self.store.add_observation(self.event, "site-b", "automatico", ["9999"] * 5)
        event = next(e for e in self.store.events() if e["id"] == self.event)
        self.assertEqual(presentation([event], self.now, True, False)["events"][0]["display"], "conflito")

    def test_operator_can_remove_wrong_provisional_prize(self):
        self.store.add_provisional(self.event, 1, "2588", "Canal acompanhado")
        self.assertTrue(self.store.clear_provisional(self.event, 1)["removed"])
        self.assertFalse(self.store.clear_provisional(self.event, 1)["removed"])
        event = next(e for e in self.store.events() if e["id"] == self.event)
        self.assertIsNone(event["provisional"][0])
        self.assertEqual(self.store.audit()[0]["action"], "premio_provisorio_retirado")

    def test_rio_accepts_sixth_and_seventh_announcements_but_federal_does_not(self):
        self.store.add_provisional(self.event, 6, "0385", "Canal acompanhado")
        self.store.add_provisional(self.event, 7, "8008", "Canal acompanhado")
        federal = self.store.add_event("federal", self.now.isoformat(), "Federal")
        with self.assertRaises(ValueError):
            self.store.add_provisional(federal, 6, "081944", "Canal acompanhado")
        numbers = ["2588", "0001", "4567", "9000", "0192"]
        self.store.add_observation(self.event, "site-a", "automatico", numbers)
        self.store.add_observation(self.event, "site-b", "automatico", numbers)
        event = next(e for e in self.store.events() if e["id"] == self.event)
        self.assertEqual(len(event["provisional"]), 7)
        self.assertEqual([p["value"] for p in event["provisional"][5:]], ["0385", "8008"])
        self.assertEqual(event["provisional_corrections"], [])

    def test_new_provisional_prize_gets_immediate_rio_look_focus(self):
        other = self.store.add_event("look", self.now.isoformat(), "Look ao vivo")
        self.store.add_provisional(self.event, 1, "2588", "Canal acompanhado")
        self.store.add_provisional(other, 1, "5288", "Canal acompanhado")
        self.store.add_provisional(self.event, 2, "0001", "Canal acompanhado")
        with self.store.lock, self.store.db:
            self.store.db.execute("UPDATE provisional_prizes SET entered_at=? WHERE event_id=?",
                                  ((self.now - timedelta(seconds=3)).isoformat(timespec="seconds"), other))
        events = self.store.events()
        now = datetime.now(TZ)
        shown = presentation(events, now, True, False)
        self.assertEqual(on_air(shown, now, "auto")["game"], "rio")
        self.assertEqual(on_air(shown, now, "rio")["game"], "rio")
        self.assertEqual(on_air(shown, now, "look")["game"], "look")


class UpgradeTests(unittest.TestCase):
    def test_existing_3_0_database_keeps_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.sqlite3"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE events (id TEXT PRIMARY KEY, game TEXT NOT NULL, draw_at TEXT NOT NULL, "
                       "label TEXT NOT NULL, created_at TEXT NOT NULL, confirmed_at TEXT)")
            db.execute("INSERT INTO events VALUES (?,?,?,?,?,NULL)",
                       ("old-event", "rio", "2026-11-26T14:20:00-03:00", "PT antigo", "2026-11-26T12:00:00-03:00"))
            db.commit()
            db.close()
            store = Store(path)
            try:
                event = store.events()[0]
                self.assertEqual(event["id"], "old-event")
                self.assertEqual(event["origin"], "manual")
                store.set_event_canceled("old-event", True, "Teste da atualização")
                self.assertIsNotNone(store.events()[0]["canceled_at"])
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
