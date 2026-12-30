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

    def test_bicho_certo_decoration_classes_preserve_rio_and_look(self):
        data = {**pages("rio"), **pages("look")}
        for game in ("rio", "look"):
            source = ("bichocerto", game)
            data[source] = data[source].replace(
                'class="col-lg-4 mb-4"', 'class="col-lg-4 mb-4 bc-result-natal-card"')
        results = {row["game"]: row["prizes"] for row in project(NOW, data)["live"]}
        self.assertEqual(results, {
            "rio": ["6909", "6389", "5213", "9259", "8731", "6501", "141"],
            "look": ["6967", "1659", "7967", "9694", "6952", "3239", "558"],
        })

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

    def test_federal_explicit_month_and_exceptions(self):
        now=datetime(2026,12,2,19,0,tzinfo=TZ)
        state=empty_state(now)
        self.assertEqual([x["draw_at"] for x in state["federal_calendar"]],
            [datetime(2026,12,d,h,tzinfo=TZ).isoformat() for d,h in [(2,20),(6,11),(9,20),(13,11),(16,20),(20,11),(23,20)]])
        self.assertTrue(any(x["game"]=="federal" and x["draw_at"]==datetime(2026,12,2,20,0,tzinfo=TZ).isoformat() for x in state["agenda"]))
        self.assertEqual(state["live"],[])
        end=empty_state(datetime(2026,12,27,10,0,tzinfo=TZ))
        self.assertFalse(any(x["game"]=="federal" for x in end["agenda"]))
        january=empty_state(datetime(2027,1,3,10,0,tzinfo=TZ))
        self.assertEqual(january["federal_calendar"],[])
        self.assertFalse(any(x["game"]=="federal" for x in january["agenda"]))

    def test_federal_date_identity_not_rewritten_by_calendar(self):
        now=datetime(2026,12,2,20,10,tzinfo=TZ)
        p={"tipoJogo":"LOTERIA_FEDERAL","dataApuracao":"02/12/2026","numero":123,
           "listaDezenas":["000001","000002","000003","000004","000005"]}
        state=project(now,{("caixa_federal","federal"):p})
        self.assertEqual(state["live"][0]["draw_at"],datetime(2026,12,2,0,0,tzinfo=TZ).isoformat())
        self.assertTrue(any(x["draw_at"]==datetime(2026,12,2,20,0,tzinfo=TZ).isoformat() for x in state["federal_calendar"]))

    def test_federal_followup_without_monthly_release(self):
        now=datetime(2027,1,3,10,0,tzinfo=TZ)
        p={"tipoJogo":"LOTERIA_FEDERAL","dataApuracao":"23/12/2026","numero":123,
           "listaDezenas":["000001","000002","000003","000004","000005"],
           "dataProximoConcurso":"03/01/2027","numeroConcursoProximo":124}
        state=project(now,{("caixa_federal","federal"):p})
        self.assertEqual([x["draw_at"] for x in state["federal_calendar"]],
                         [datetime(2027,1,3,11,tzinfo=TZ).isoformat()])
        self.assertTrue(any(x["game"]=="federal" for x in state["agenda"]))
        self.assertEqual(state["live"][0]["draw_at"],datetime(2026,12,23,0,tzinfo=TZ).isoformat())
        self.assertNotIn("prizes",state["federal_calendar"][0])
        p.update(dataApuracao="03/01/2027",numero=124,dataProximoConcurso="06/01/2027",numeroConcursoProximo=125)
        state=project(datetime(2027,1,3,11,10,tzinfo=TZ),{("caixa_federal","federal"):p})
        self.assertEqual([x["draw_at"] for x in state["federal_calendar"]],
            [datetime(2027,1,3,11,tzinfo=TZ).isoformat(),datetime(2027,1,6,20,tzinfo=TZ).isoformat()])

    def test_federal_followup_rejects_invalid_or_conflicting_dates(self):
        p={"tipoJogo":"LOTERIA_FEDERAL","dataApuracao":"23/12/2026","numero":123,
           "listaDezenas":["000001","000002","000003","000004","000005"],
           "dataProximoConcurso":"27/12/2026","numeroConcursoProximo":124}
        now=datetime(2026,12,26,10,0,tzinfo=TZ)
        state=empty_state(now,p)
        self.assertFalse(any(x["game"]=="federal" for x in state["agenda"]))
        now=datetime(2027,1,3,10,0,tzinfo=TZ)
        for patch in ({"dataProximoConcurso":"03/01/2027","numeroConcursoProximo":999},
                      {"dataProximoConcurso":"04/01/2027"},
                      {"dataProximoConcurso":"03/01/2027","tipoJogo":"MEGA_SENA"},
                      {"dataProximoConcurso":"03/01/2027","listaDezenas":[]},
                      {"dataProximoConcurso":"31/01/2027"},
                      {"dataProximoConcurso":"invalid"}):
            with self.subTest(patch=patch):
                self.assertEqual(empty_state(now,{**p,**patch})["federal_calendar"],[])

    def test_legacy_and_calendar_clients_receive_compatible_agendas(self):
        from server import state_for_client
        from feed import schedule
        from kiara3.core import parse_time
        now=datetime(2026,12,2,19,0,tzinfo=TZ)
        state=empty_state(now)
        state["live"]=[{"game":"federal","draw_at":"2026-11-25T00:00:00-03:00","prizes":["000001"]}]
        original=dict(state)
        old=state_for_client(state)
        new=state_for_client(state,"2")
        expected=[e["draw_at"] for e in schedule(now) if parse_time(e["draw_at"])>now][:28]
        self.assertEqual([e["draw_at"] for e in old["agenda"]],expected)
        self.assertTrue(all(e["game"]!="federal" for e in old["agenda"]))
        self.assertNotIn("federal_calendar",old)
        self.assertEqual(old["next"],old["agenda"][0]["label"]+" · "+old["agenda"][0]["date"])
        self.assertTrue(any(e["game"]=="federal" for e in new["agenda"]))
        self.assertEqual(new["federal_calendar"],state["federal_calendar"])
        self.assertEqual(old["live"],new["live"])
        self.assertEqual(old["history"],new["history"])
        self.assertNotIn("_legacy_agenda",old)
        self.assertNotIn("_legacy_agenda",new)
        self.assertEqual(state,original)
        self.assertEqual(state_for_client(state,"unknown"),old)

    def test_calendar_projection_survives_archive_without_database(self):
        from archive import Archive
        from server import state_for_client
        state=Archive(None).sync(empty_state(datetime(2026,12,2,19,0,tzinfo=TZ)))
        self.assertEqual(state_for_client(state)["archive_status"],"não configurado")
        self.assertEqual(state_for_client(state,"2")["federal_calendar"],state["federal_calendar"])

if __name__=="__main__":unittest.main()
