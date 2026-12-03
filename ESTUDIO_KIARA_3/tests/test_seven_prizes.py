"""Seven-prize regressions using excerpts captured from both sites on 28/11/2026."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from kiara3.core import TZ, normalize_prizes, reconcile
from kiara3.sources import Poller, parse_bichocerto, parse_bicholoterias
from kiara3.storage import Store


FIXTURES = Path(__file__).parent / "fixtures"
PRIZES = ["6967", "1659", "7967", "9694", "6952", "3239", "558"]


def observation(source, prizes):
    return {"source_id": source, "method": "automatico", "prizes": prizes}


class SevenPrizeTests(unittest.TestCase):
    def test_normalization_keeps_published_centena_without_inventing_zero(self):
        self.assertEqual(normalize_prizes("look", PRIZES), tuple(PRIZES))
        self.assertEqual(normalize_prizes("rio", PRIZES[:6]), tuple(PRIZES[:6]))
        self.assertEqual(normalize_prizes("rio", PRIZES[:6] + ["0558"])[6], "0558")
        for game, prizes in (("rio", PRIZES[:4]), ("rio", ["967"] + PRIZES[1:]),
                             ("look", PRIZES[:5] + ["239", "558"]),
                             ("look", PRIZES[:6] + ["58"]),
                             ("federal", ["081944"] * 7)):
            with self.subTest(game=game, prizes=prizes), self.assertRaises(ValueError):
                normalize_prizes(game, prizes)

    def test_historical_five_and_new_seven_confirm_only_shared_positions(self):
        result = reconcile([observation("old", PRIZES[:5]), observation("new", PRIZES)])
        self.assertEqual(result["status"], "confirmado_automatico")
        self.assertEqual(result["prizes"], PRIZES[:5])
        self.assertEqual(result["confirmed_count"], 5)
        self.assertEqual([p["status"] for p in result["positions"]], ["confirmado"] * 5 + ["pendente"] * 2)
        self.assertIsNone(result["positions"][6]["value"])
        self.assertEqual(result["positions"][6]["sources"], ["new"])

    def test_two_sources_must_confirm_each_additional_position(self):
        result = reconcile([observation("a", PRIZES[:6]), observation("b", PRIZES)])
        self.assertEqual(result["prizes"], PRIZES[:6])
        result = reconcile([observation("a", PRIZES), observation("b", PRIZES)])
        self.assertEqual(result["prizes"], PRIZES)
        self.assertEqual(result["confirmed_count"], 7)
        duplicate = reconcile([observation("a", PRIZES), observation("a", PRIZES)])
        self.assertEqual(duplicate["status"], "pendente")

    def test_extra_position_conflict_blocks_all_numbers(self):
        for position, other in ((5, "9999"), (6, "999"), (6, "0558")):
            wrong = PRIZES.copy()
            wrong[position] = other
            result = reconcile([observation("a", PRIZES), observation("b", wrong)])
            self.assertEqual(result["status"], "conflito")
            self.assertIsNone(result["prizes"])

    def test_real_tables_use_seven_prize_variant_not_ten_prize_extras(self):
        draw = "2026-11-28T14:20:00-03:00"
        for game, expected in (("look", PRIZES),
                               ("rio", ["6909", "6389", "5213", "9259", "8731", "6501", "141"])):
            with self.subTest(game=game):
                first = (FIXTURES / f"{game}_bichocerto_2026-11-28.html").read_text(encoding="utf-8")
                second = (FIXTURES / f"{game}_bicholoterias_2026-11-28.html").read_text(encoding="utf-8")
                self.assertEqual(parse_bichocerto(first, game, draw), expected)
                self.assertEqual(parse_bicholoterias(second, game, draw), expected)

    def test_poller_collects_all_seven_and_revokes_on_extra_conflict(self):
        class Clock:
            @staticmethod
            def now(tz):
                return datetime(2026, 11, 28, 14, 25, tzinfo=TZ)

        first = (FIXTURES / "look_bichocerto_2026-11-28.html").read_text(encoding="utf-8")
        second = (FIXTURES / "look_bicholoterias_2026-11-28.html").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "poller.sqlite3")
            try:
                store.add_event("look", "2026-11-28T14:20:00-03:00", "Look")
                store.set_setting("publishing", True)
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                def page(url):
                    return first if "bichocerto" in url else second
                with patch("kiara3.sources.fetch_page", side_effect=page), patch(
                        "kiara3.sources.datetime", Clock), patch("kiara3.storage.datetime", Clock):
                    poller.poll_once()
                    self.assertEqual(store.events()[0]["verification"]["prizes"], PRIZES)
                    self.assertEqual(store.publications()[0]["prizes"], PRIZES)
                    second = second.replace('class="milhar">558', 'class="milhar">559')
                    poller.poll_once()
                    self.assertEqual(store.events()[0]["verification"]["status"], "conflito")
                    self.assertEqual(store.publications()[0]["action"], "retirado")
            finally:
                store.close()

    def test_unlabeled_or_duplicate_extra_position_cannot_be_inferred(self):
        page = (FIXTURES / "look_bicholoterias_2026-11-28.html").read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            parse_bicholoterias(page.replace("Soma", ""), "look", "2026-11-28T14:20:00-03:00")
        first = (FIXTURES / "look_bichocerto_2026-11-28.html").read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            parse_bichocerto(first.replace('id="14-p10_6"', 'id="14-p7_6"'),
                            "look", "2026-11-28T14:20:00-03:00")

    def test_confirmed_five_keeps_extra_announcements_provisional_until_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "results.sqlite3")
            try:
                event_id = store.add_event("look", datetime.now(TZ).isoformat(), "Look")
                store.add_observation(event_id, "site-a", "automatico", PRIZES[:5])
                store.add_observation(event_id, "site-b", "automatico", PRIZES[:5])
                store.add_provisional(event_id, 6, "9999", "YouTube: voz/OCR")
                store.add_provisional(event_id, 7, "558", "YouTube: voz/OCR")
                event = store.events()[0]
                self.assertEqual(event["verification"]["prizes"], PRIZES[:5])
                self.assertEqual(event["provisional"][6]["value"], "558")
                self.assertEqual(event["provisional"][6]["source"], "YouTube: voz/OCR")
                store.add_observation(event_id, "site-a", "automatico", PRIZES)
                self.assertEqual(store.events()[0]["provisional_corrections"], [])
                store.add_observation(event_id, "site-b", "automatico", PRIZES)
                event = store.events()[0]
                self.assertEqual(event["verification"]["prizes"], PRIZES)
                self.assertEqual(event["provisional_corrections"],
                                 [{"position": 6, "before": "9999", "after": "3239"}])
                with self.assertRaises(ValueError):
                    store.add_provisional(event_id, 7, "559", "YouTube: voz/OCR")
            finally:
                store.close()
