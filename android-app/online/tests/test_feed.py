from datetime import datetime
from pathlib import Path
import unittest
from kiara3.core import TZ
from feed import project, empty_state

FIX=Path(__file__).parent/"fixtures"
NOW=datetime(2026,11,28,15,0,tzinfo=TZ)
def pages(game):
    return {(s,game):(FIX/f"{game}_{s}_2026-11-28.html").read_text() for s in ("bichocerto","bicholoterias")}

class FeedTests(unittest.TestCase):
    def test_real_historical_fixture_seven_both(self):
        data={**pages("rio"),**pages("look")}
        result=project(NOW,data)
        by_game={x["game"]:x for x in result["live"]}
        self.assertEqual(by_game["rio"]["prizes"],["6909","6389","5213","9259","8731","6501","141"])
        self.assertEqual(by_game["look"]["prizes"],["6967","1659","7967","9694","6952","3239","558"])
        self.assertEqual(len(by_game["look"]["sources"]),2)
        self.assertTrue(all(x["draw_at"]<=NOW.isoformat() for x in result["history"]))
    def test_one_source_never_confirms(self):
        data=pages("look");del data[("bicholoterias","look")]
        self.assertEqual(project(NOW,data)["live"],[])
    def test_conflict_blocks_draw(self):
        data=pages("look")
        data[("bicholoterias","look")]=data[("bicholoterias","look")].replace('class="milhar">558','class="milhar">559')
        r=project(NOW,data)
        self.assertFalse(any(x["game"]=="look" and x["draw_at"].startswith("2026-11-28T14:20") for x in r["history"]))
    def test_future_draw_not_published(self):
        self.assertEqual(project(datetime(2026,11,28,14,0,tzinfo=TZ),pages("look"))["live"],[])
    def test_empty_sources_reference_agenda_only(self):
        r=project(NOW,{})
        self.assertEqual(r["live"],[]);self.assertEqual(r["history"],[])
        self.assertTrue(r["agenda"])
        self.assertTrue(all("referência" in a["label"] for a in r["agenda"]))
        self.assertTrue(all(a["game"]!="federal" for a in r["agenda"]))
    def test_official_federal_date_only(self):
        p={"tipoJogo":"LOTERIA_FEDERAL","dataApuracao":"25/11/2026","numero":123,
           "listaDezenas":["000001","000002","000003","000004","000005"]}
        result=project(NOW,{("caixa_federal","federal"):p})["live"]
        self.assertEqual(result[0]["date"],"25/11/2026")
        self.assertEqual(result[0]["sources"],["CAIXA"])
        self.assertEqual(result[0]["status"],"Fonte oficial CAIXA")
    def test_invalid_federal_does_not_publish(self):
        self.assertEqual(project(NOW,{("caixa_federal","federal"):{"tipoJogo":"LOTERIA_FEDERAL"}})["live"],[])
    def test_agenda_has_no_prizes(self):
        self.assertTrue(all("prizes" not in x for x in empty_state(NOW)["agenda"]))

if __name__=="__main__":unittest.main()
