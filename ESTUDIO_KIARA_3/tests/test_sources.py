import unittest
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch

from kiara3.core import TZ
from kiara3.sources import Poller, ResultPending, parse_bichocerto, parse_bicholoterias, parse_caixa_federal, upgrade_default_sources
from kiara3.storage import Store


class SourceParserTests(unittest.TestCase):
    def test_upgrade_adds_caixa_only_to_default_source_pair(self):
        original = {"sources": [{"id": "bichocerto", "type": "bichocerto"},
                                {"id": "bicholoterias", "type": "bicholoterias"}]}
        updated, changed = upgrade_default_sources(original)
        self.assertTrue(changed)
        self.assertEqual(updated["sources"][-1], {"id": "caixa_federal", "type": "caixa_federal"})
        custom, changed = upgrade_default_sources({"sources": [{"id": "meu_feed", "url": "https://example.org"}]})
        self.assertFalse(changed)
        self.assertEqual(len(custom["sources"]), 1)
    def setUp(self):
        self.draw = "2026-11-25T14:20:00-03:00"
        self.values = ["6091", "5195", "8031", "4288", "7007"]
        self.bc = ('<div class="col-lg-4 mb-4" id="div_display_14">'
                   '<h5 class="card-title p-0 text-light">Resultado PT-RJ 14:30</h5>'
                   '<p class="text-light small mb-0">25/11/2026 - bichocerto.com</p>'
                   + '<table>' + ''.join(f'<tr><td>{i}º</td><td><a href="https://bichocerto.com/estatisticas/consulta/milhar/?m={v}&l=rj">{v}</a></td></tr>'
                             for i, v in enumerate(self.values, 1)) + '</table></div>')
        self.bl = ('<section data-ajax-quadrante-index="6" '
                   'data-ajax-slot-base="14 Horas PT (14h20min)" '
                   'data-ajax-data-alvo="2026-11-25" '
                   'data-ajax-tem-resultado="1"><table>'
                   + ''.join(f'<tr><td class="premio">{i}º</td><td class="milhar">{v}</td></tr>' for i, v in enumerate(self.values, 1))
                   + '</table></section>')

    def test_two_sources_agree_on_known_extraction(self):
        self.assertEqual(parse_bichocerto(self.bc, "rio", self.draw), self.values)
        self.assertEqual(parse_bicholoterias(self.bl, "rio", self.draw), self.values)

    def test_wrong_date_and_incomplete_result_blocked(self):
        with self.assertRaises(ValueError):
            parse_bichocerto(self.bc, "rio", "2026-11-26T14:20:00-03:00")
        with self.assertRaises(ValueError):
            parse_bicholoterias(self.bl.replace('data-ajax-tem-resultado="1"',
                                               'data-ajax-tem-resultado="0"'), "rio", self.draw)
        with self.assertRaises(ValueError):
            parse_bicholoterias(self.bl.replace('<td class="milhar">7007</td>', ''), "rio", self.draw)

    def test_unknown_schedule_blocked(self):
        with self.assertRaises(ValueError):
            parse_bichocerto(self.bc, "rio", "2026-11-25T14:30:00-03:00")

    def test_rio_2120_maps_to_source_2130(self):
        page = self.bc.replace("PT-RJ 14:30", "COR-RJ 21:30")
        self.assertEqual(parse_bichocerto(page, "rio", "2026-11-25T21:20:00-03:00"), self.values)

    def test_rio_1820_two_sources(self):
        first = self.bc.replace("PT-RJ 14:30", "PTN-RJ 18:30")
        second = self.bl.replace("14 Horas PT (14h20min)", "18 Horas PTN (18h20min)")
        draw = "2026-11-25T18:20:00-03:00"
        self.assertEqual(parse_bichocerto(first, "rio", draw), self.values)
        self.assertEqual(parse_bicholoterias(second, "rio", draw), self.values)

    def test_caixa_ticket_keeps_six_digits_and_checks_draw_date(self):
        payload = {"numero": 6120, "tipoJogo": "LOTERIA_FEDERAL", "dataApuracao": "25/11/2026",
                   "listaDezenas": ["081944", "041393", "022506", "062946", "036546"]}
        self.assertEqual(parse_caixa_federal(payload, "2026-11-25T20:00:00-03:00"), payload["listaDezenas"])
        with self.assertRaises(ResultPending):
            parse_caixa_federal(payload, "2026-11-26T20:00:00-03:00")
        with self.assertRaises(ValueError):
            parse_caixa_federal({**payload, "listaDezenas": payload["listaDezenas"][:4]},
                                "2026-11-25T20:00:00-03:00")

    def test_caixa_prefills_candidate_without_single_source_publication(self):
        now = datetime.now(TZ)
        payload = {"numero": 6120, "tipoJogo": "LOTERIA_FEDERAL",
                   "dataApuracao": now.strftime("%d/%m/%Y"),
                   "listaDezenas": ["081944", "041393", "022506", "062946", "036546"]}
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "federal.sqlite3")
            try:
                event_id = store.add_event("federal", now.isoformat(), "Concurso Federal")
                store.set_setting("publishing", True)
                poller = Poller(store, [{"id": "caixa_federal", "type": "caixa_federal"}])
                with patch("kiara3.sources.fetch_caixa", return_value=payload):
                    poller.poll_once()
                event = next(e for e in store.events() if e["id"] == event_id)
                self.assertEqual(event["verification"]["status"], "pendente")
                self.assertEqual(store.publications(), [])
                self.assertEqual(event["verification"]["sources"], ["caixa_federal"])
            finally:
                store.close()

    def test_poller_confirms_from_two_html_sources(self):
        class Clock:
            @staticmethod
            def now(tz):
                return datetime(2026, 11, 25, 14, 25, tzinfo=TZ)

        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.sqlite3")
            try:
                event = store.add_event("rio", self.draw, "PT 14h20")
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                with patch("kiara3.sources.datetime", Clock), patch(
                    "kiara3.sources.fetch_page", side_effect=lambda url: self.bc if "bichocerto" in url else self.bl
                ):
                    poller.poll_once()
                verification = next(e for e in store.events() if e["id"] == event)["verification"]
                self.assertEqual(verification["status"], "confirmado_automatico")
                self.assertEqual(verification["prizes"], self.values)
            finally:
                store.close()

    def test_delayed_result_still_gets_polled(self):
        class LateClock:
            @staticmethod
            def now(tz):
                return datetime(2026, 11, 25, 15, 5, tzinfo=TZ)

        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "late.sqlite3")
            try:
                event = store.add_event("rio", self.draw, "PT 14h20")
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                with patch("kiara3.sources.datetime", LateClock), patch(
                    "kiara3.sources.fetch_page", side_effect=lambda url: self.bc if "bichocerto" in url else self.bl
                ):
                    poller.poll_once()
                self.assertEqual(store.events()[0]["verification"]["status"], "confirmado_automatico")
            finally:
                store.close()

    def test_unpublished_result_is_waiting_not_source_failure(self):
        class Clock:
            @staticmethod
            def now(tz):
                return datetime(2026, 11, 25, 14, 25, tzinfo=TZ)

        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "pending.sqlite3")
            try:
                store.add_event("rio", self.draw, "PT 14h20")
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"}])
                with patch("kiara3.sources.datetime", Clock), patch("kiara3.sources.fetch_page", return_value="<html></html>"):
                    poller.poll_once()
                self.assertEqual(poller.status()["bichocerto"]["status"], "aguardando")
                self.assertEqual(store.audit()[0]["action"], "fonte_aguardando")
            finally:
                store.close()

    def test_simultaneous_games_have_separate_source_diagnostics(self):
        class Clock:
            @staticmethod
            def now(tz):
                return datetime(2026, 11, 25, 14, 25, tzinfo=TZ)

        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "simultaneous.sqlite3")
            try:
                rio = store.add_event("rio", self.draw, "PT 14h20")
                look = store.add_event("look", self.draw, "Look 14h20")
                bc_look = self.bc.replace("PT-RJ 14:30", "LOOK-GO 14:20")
                bl_look = self.bl.replace("14 Horas PT (14h20min)", "14 Horas (14h20min)")
                def page(url):
                    if "bichocerto" in url:
                        return bc_look if "/lk/" in url else self.bc
                    return bl_look if "look-loterias" in url else self.bl
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                with patch("kiara3.sources.datetime", Clock), patch("kiara3.sources.fetch_page", side_effect=page):
                    poller.poll_once()
                status = poller.status()["bichocerto"]["events"]
                self.assertEqual({rio, look}, set(status))
                self.assertEqual(status[rio]["status"], "ok")
                self.assertEqual(status[look]["status"], "ok")
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
