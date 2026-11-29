from kiara3 import __version__
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from kiara3.core import TZ
from kiara3.server import KiaraServer
from kiara3.storage import Store
from SUPERVISOR_KIARA_3 import health


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = Store(Path(cls.tmp.name) / "test.sqlite3")
        cls.config_path = Path(cls.tmp.name) / "config.json"
        cls.config_path.write_text("{}", encoding="utf-8")
        cls.server = KiaraServer(("127.0.0.1", 0), cls.store,
                                 {"sources": [{"id": "caixa_federal", "type": "caixa_federal"}]}, cls.config_path)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.store.close()
        cls.tmp.cleanup()

    def request(self, path, data=None, token=True):
        headers = {}
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
            if token:
                headers["X-Kiara-Token"] = self.server.token
        return urlopen(Request(f"http://127.0.0.1:{self.port}{path}", body, headers), timeout=4)

    def test_pages_and_token(self):
        self.assertEqual(self.request("/healthz").status, 200)
        self.assertTrue(health(self.port)["ok"])
        self.assertIn(b"PALPITES", self.request("/painel").read())
        self.assertIn(b"live-shell", self.request("/live").read())
        with self.assertRaises(HTTPError) as cm:
            self.request("/api/settings", {"key": "publishing", "value": True}, token=False)
        self.assertEqual(cm.exception.code, 403)

    def test_frontend_assets_refresh_after_update(self):
        self.assertEqual(self.request('/static/style.css').headers['Cache-Control'], 'no-store')
        self.assertEqual(self.request('/static/painel.js').headers['Cache-Control'], 'no-store')
        panel = self.request('/painel').read()
        self.assertIn(('/static/style.css?v=' + __version__).encode(), panel)
        self.assertIn(('/static/painel.js?v=' + __version__).encode(), panel)

    def test_nearest_event_remains_visible_with_large_agenda(self):
        now = datetime.now(TZ)
        near_id = self.store.add_event("rio", (now+timedelta(minutes=20)).isoformat(), "Próxima")
        for index in range(101):
            self.store.add_event("rio", (now+timedelta(days=index+1)).isoformat(), f"Futura {index}")
        state = json.load(self.request("/api/state"))
        self.assertLessEqual(len(state["events"]), 100)
        self.assertIn(near_id, {event["id"] for event in state["events"]})

    def test_calendar_persists_and_can_cancel(self):
        result = json.load(self.request("/api/calendar/weekly", {
            "game": "look", "label": "PT de teste", "time": "14:20",
            "weekdays": [0, 1, 2, 3, 4, 5, 6],
        }))
        self.assertTrue(result["ok"])
        self.assertEqual(json.loads(self.config_path.read_text())["agenda"]["weekly"][0]["game"], "look")
        event = next(e for e in self.store.events(limit=None) if e["origin"] == "agenda")
        self.assertEqual(event["game"], "look")
        result = json.load(self.request("/api/events/cancel", {
            "event_id": event["id"], "canceled": True, "reason": "Suspensa para teste",
        }))
        self.assertTrue(result["ok"])
        self.assertEqual(next(e for e in self.store.events(limit=None) if e["id"] == event["id"])["cancel_reason"],
                         "Suspensa para teste")

    def test_api_flow(self):
        at = datetime.now(TZ).isoformat()
        result = json.load(self.request("/api/events", {"game": "rio", "draw_at": at, "label": "Teste"}))
        eid = result["id"]
        values = ["1234"]*5
        a = json.load(self.request("/api/observations", {"event_id": eid, "source_id": "site-a", "prizes": values}))
        self.assertEqual(a["status"], "pendente")
        b = json.load(self.request("/api/observations", {"event_id": eid, "source_id": "site-b", "prizes": values}))
        self.assertEqual(b["status"], "confirmado_manual")
        state = json.load(self.request("/api/state"))
        self.assertFalse(state["publishing"])
        self.assertEqual(state["presentation"]["phase"], "espera")
        json.load(self.request("/api/settings", {"key": "publishing", "value": True}))
        state = json.load(self.request("/api/state"))
        self.assertEqual(state["presentation"]["phase"], "resultados")
        json.load(self.request("/api/settings", {"key": "hold", "value": True}))
        self.assertEqual(json.load(self.request("/api/state"))["presentation"]["phase"], "emergencia")

    def test_manual_entry_cannot_replace_configured_automatic_source(self):
        eid = json.load(self.request("/api/events", {"game": "federal",
                           "draw_at": datetime.now(TZ).isoformat(), "label": "Concurso teste"}))["id"]
        with self.assertRaises(HTTPError) as result:
            self.request("/api/observations", {"event_id": eid, "source_id": "caixa_federal",
                                               "prizes": ["081944"] * 5})
        self.assertEqual(result.exception.code, 400)

    def test_provisional_prize_is_visible_but_not_confirmed(self):
        eid = json.load(self.request("/api/events", {"game": "rio",
                           "draw_at": datetime.now(TZ).isoformat(), "label": "Ao vivo"}))["id"]
        json.load(self.request("/api/settings", {"key": "hold", "value": False}))
        json.load(self.request("/api/settings", {"key": "publishing", "value": True}))
        item = json.load(self.request("/api/provisional", {"event_id": eid, "position": 1,
                           "value": "2588", "source": "Narração da live"}))
        self.assertEqual(item["value"], "2588")
        event = next(e for e in json.load(self.request("/api/state"))["events"] if e["id"] == eid)
        self.assertEqual(event["provisional"][0]["value"], "2588")
        self.assertEqual(event["verification"]["status"], "aguardando")
        with self.assertRaises(HTTPError) as result:
            self.request("/api/provisional", {"event_id": eid, "position": 0,
                                               "value": "2588", "source": "Narração"})
        self.assertEqual(result.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
