from datetime import datetime
import unittest

from kiara3.core import TZ, reconcile
from feed import empty_state, position_check_item, project

NOW = datetime(2026, 12, 2, 11, 25, tzinfo=TZ)
EVENT = {"game":"rio","label":"Rio · referência","draw_at":"2026-12-02T11:20:00-03:00"}

def row(origin, values):
    return {"source_id":origin,"method":"automatico","prizes":values}

class PositionChecksTests(unittest.TestCase):
    def item(self, *rows):
        return position_check_item(EVENT,reconcile(list(rows)))

    def test_first_position_requires_two_sources(self):
        item=self.item(row("bichocerto",["0123"]))
        self.assertEqual(item["confirmed_count"],0)
        self.assertIsNone(item["positions"][0]["value"])
        self.assertEqual(item["positions"][0]["status"],"pending")

    def test_first_position_can_be_independently_confirmed(self):
        item=self.item(row("bichocerto",["0123"]),row("bicholoterias",["0123"]))
        self.assertEqual(item["confirmed_count"],1)
        self.assertEqual(item["positions"][0]["value"],"0123")
        self.assertEqual(item["positions"][0]["status"],"confirmed")
        self.assertEqual(len(item["positions"]),7)
        self.assertTrue(all(p["value"] is None for p in item["positions"][1:]))
        self.assertEqual(item["position_state"],"partial")

    def test_repeated_origin_is_not_second_source(self):
        item=self.item(row("bichocerto",["0123"]),row("bichocerto",["0123"]))
        self.assertEqual(item["confirmed_count"],0)

    def test_unknown_origin_is_not_second_source(self):
        item=self.item(row("bichocerto",["0123"]),row("unknown",["0123"]))
        self.assertEqual(item["confirmed_count"],0)

    def test_conflict_withholds_entire_draw_under_current_policy(self):
        item=self.item(row("bichocerto",["0123","0456"]),row("bicholoterias",["0123","0457"]))
        self.assertEqual(item["position_state"],"conflict")
        self.assertEqual(item["confirmed_count"],0)
        self.assertTrue(all(p["value"] is None for p in item["positions"]))
        self.assertEqual(item["positions"][0]["status"],"withheld")
        self.assertEqual(item["positions"][1]["status"],"conflict")

    def test_seventh_position_width_preserved(self):
        values=["0000","0123","0456","0789","0001","0002","062"]
        item=self.item(row("bichocerto",values),row("bicholoterias",values))
        self.assertEqual(item["position_state"],"complete")
        self.assertEqual(item["confirmed_count"],7)
        self.assertEqual(item["positions"][6]["value"],"062")

    def test_invalid_width_never_published(self):
        item=self.item(row("bichocerto",["123"]),row("bicholoterias",["123"]))
        self.assertEqual(item["confirmed_count"],0)

    def test_default_feed_keeps_optional_contract_empty(self):
        self.assertEqual(empty_state(NOW)["position_checks"],[])
        state=project(NOW,{})
        self.assertEqual(state["position_checks"],[])
        self.assertEqual(state["live"],[])
        self.assertEqual(state["history"],[])

if __name__=="__main__":unittest.main()
