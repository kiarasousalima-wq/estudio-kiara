import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import URLError, HTTPError

from kiara3.core import TZ
from kiara3.sources import Poller, retry_timeout
from kiara3.storage import Store

DRAW = "2026-11-28T14:20:00-03:00"
FIXTURES = Path(__file__).parent / "fixtures"


class Clock:
    @staticmethod
    def now(tz):
        return datetime(2026, 11, 28, 14, 25, tzinfo=TZ)


class TimeoutTests(unittest.TestCase):
    def test_timeout_retry_once(self):
        for error in (TimeoutError("read timeout"), URLError(TimeoutError("read timeout"))):
            with self.subTest(error=error), patch("kiara3.sources.time.sleep") as sleep:
                operation = Mock(side_effect=[error, "ok"])
                self.assertEqual(retry_timeout(operation), "ok")
                self.assertEqual(operation.call_count, 2)
                sleep.assert_called_once_with(0.5)

    def test_no_retry_non_timeout(self):
        for error in (ValueError("bad page"), URLError("DNS"), HTTPError("https://example.invalid", 429, "rate limit", {}, None)):
            with self.subTest(error=error), patch("kiara3.sources.time.sleep") as sleep:
                operation = Mock(side_effect=error)
                with self.assertRaises(type(error)):
                    retry_timeout(operation)
                operation.assert_called_once()
                sleep.assert_not_called()

    def test_persistent_timeout_does_not_remove_confirmed_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.sqlite3")
            try:
                event = store.add_event("rio", DRAW, "Rio")
                first = (FIXTURES / "rio_bichocerto_2026-11-28.html").read_text(encoding="utf-8")
                second = (FIXTURES / "rio_bicholoterias_2026-11-28.html").read_text(encoding="utf-8")
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                with patch("kiara3.sources.datetime", Clock), patch("kiara3.sources.time.sleep"):
                    with patch("kiara3.sources.fetch_page", side_effect=lambda u: first if "bichocerto" in u else second):
                        poller.poll_once()
                    original = store.events()[0]["verification"]
                    self.assertEqual(original["status"], "confirmado_automatico")
                    self.assertEqual(len(original["prizes"]), 7)
                    old_at = poller.status()["bichocerto"]["events"][event]["last_ok_at"]
                    def failed(u):
                        if "bichocerto" in u:
                            raise TimeoutError("read timeout")
                        return second
                    with patch("kiara3.sources.fetch_page", side_effect=failed) as fetch:
                        poller.poll_once()
                        self.assertEqual(fetch.call_count, 3)
                    row = poller.status()["bichocerto"]["events"][event]
                    self.assertEqual(row["status"], "falha")
                    self.assertEqual(row["last_ok_at"], old_at)
                    self.assertEqual(poller.status()["bicholoterias"]["status"], "ok")
                    self.assertEqual(store.events()[0]["verification"], original)
                    with patch("kiara3.sources.fetch_page", side_effect=lambda u: first if "bichocerto" in u else second):
                        poller.poll_once()
                    self.assertEqual(poller.status()["bichocerto"]["status"], "ok")
            finally:
                store.close()

    def test_only_one_source_cannot_confirm_new_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.sqlite3")
            try:
                store.add_event("rio", DRAW, "Rio")
                second = (FIXTURES / "rio_bicholoterias_2026-11-28.html").read_text(encoding="utf-8")
                poller = Poller(store, [{"id": "bichocerto", "type": "bichocerto"},
                                        {"id": "bicholoterias", "type": "bicholoterias"}])
                def page(u):
                    if "bichocerto" in u:
                        raise URLError(TimeoutError("read timeout"))
                    return second
                with patch("kiara3.sources.datetime", Clock), patch("kiara3.sources.time.sleep"), patch("kiara3.sources.fetch_page", side_effect=page):
                    poller.poll_once()
                self.assertEqual(store.events()[0]["verification"]["status"], "pendente")
                self.assertEqual(store.publications(), [])
                self.assertNotIn("last_ok_at", poller.status()["bichocerto"])
            finally:
                store.close()
