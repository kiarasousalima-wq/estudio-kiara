import unittest, os
from datetime import datetime
from archive import Archive, merge_history
from feed import project
from kiara3.core import TZ

def row(game="rio",draw="2026-11-28T14:20:00-03:00",prizes=None):
    return {"game":game,"draw_at":draw,"label":"Rio 14:20","date":"28/11/2026 14:20",
            "prizes":prizes or ["0001","0002","0003","0004","0005","0006","007"],
            "sources":["Bicho Certo","Bicho Loterias"],"status":"Conferido em duas fontes"}

class ArchiveTests(unittest.TestCase):
    def test_current_preferred(self):
        a=row();b=row(prizes=["0010","0002","0003","0004","0005"])
        self.assertEqual(merge_history([b],[a],[]),[b])
    def test_archive_is_labeled(self):
        r=merge_history([],[row()],[])[0]
        self.assertTrue(r["archived"]);self.assertIn("Arquivado",r["status"])
    def test_explicit_conflict_excluded(self):
        a=row();self.assertEqual(merge_history([a],[a],[[a["game"],a["draw_at"]]]),[])
    def test_no_database_no_fake_history(self):
        state={"history":[row()]}
        self.assertEqual(Archive(None).sync(state)["archive_status"],"não configurado")

class ArchiveOutageTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.archive=Archive("postgresql://example.invalid/test")
        self.prior=row()
        self.archive.cached=[self.prior]
        self.archive.fingerprint="previous"
        self.failure=patch("psycopg.connect",side_effect=OSError("connection timed out"))
        self.failure.start()
        self.addCleanup(self.failure.stop)

    def test_cached_history_survives_outage_without_becoming_live(self):
        state=self.archive.sync({"history":[],"live":[]})
        self.assertEqual(state["live"],[])
        self.assertEqual(state["archive_status"],"temporariamente indisponível")
        self.assertIn("pode estar incompleto",state["history_scope"])
        self.assertTrue(state["history"][0]["archived"])
        self.assertEqual(state["history"][0]["prizes"],self.prior["prizes"])
        self.assertIsNone(self.archive.fingerprint)

    def test_withdrawal_remains_excluded_across_failed_cycles(self):
        blocked=[[self.prior["game"],self.prior["draw_at"]]]
        first=self.archive.sync({"history":[],"live":[],"withdrawals":blocked})
        second=self.archive.sync({"history":[],"live":[]})
        self.assertEqual(first["history"],[])
        self.assertEqual(second["history"],[])
        self.assertEqual(len(self.archive.blocked),1)

    def test_current_verified_correction_replaces_cached_copy(self):
        corrected=row(prizes=["0011","0002","0003","0004","0005","0006","007"])
        state=self.archive.sync({"history":[corrected],"live":[corrected]})
        self.assertEqual(state["history"],[corrected])
        self.assertEqual(state["live"],[corrected])
        self.assertEqual(len(self.archive.pending),1)

    def test_no_cached_history_does_not_invent_rows(self):
        self.archive.cached=[]
        state=self.archive.sync({"history":[],"live":[]})
        self.assertEqual(state["history"],[])
        self.assertEqual(state["live"],[])
        self.assertIn("apenas resultados verificados",state["history_scope"])

    def test_current_withdrawal_blocks_even_current_history(self):
        blocked=[[self.prior["game"],self.prior["draw_at"]]]
        state=self.archive.sync({"history":[self.prior],"live":[],"withdrawals":blocked})
        self.assertEqual(state["history"],[])

@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"),"isolated PostgreSQL test service required")
class PostgresIntegration(unittest.TestCase):
    def test_persistence_correction_and_withdrawal(self):
        import psycopg
        url=os.environ["TEST_DATABASE_URL"]
        # Only CI's isolated disposable database is used; never production.
        with psycopg.connect(url) as c:
            c.execute("CREATE TABLE IF NOT EXISTS public.verified_result_history (game text NOT NULL,draw_at timestamptz NOT NULL,payload jsonb NOT NULL,observed_at timestamptz DEFAULT now(),withdrawn boolean NOT NULL DEFAULT false,PRIMARY KEY(game,draw_at))")
        a=row()
        first=Archive(url).sync({"history":[a],"live":[a]})
        self.assertEqual(first["archive_status"],"persistente")
        self.assertEqual(first["archive_count"],1)
        second=Archive(url).sync({"history":[],"live":[]})
        self.assertEqual(second["archive_preexisting_count"],1)
        self.assertEqual(second["live"],[])
        self.assertEqual(second["history"][0]["prizes"],a["prizes"])
        self.assertTrue(second["history"][0]["archived"])
        third=Archive(url).sync({"history":[],"live":[],"withdrawals":[[a["game"],a["draw_at"]]]})
        self.assertEqual(third["archive_count"],0)
        self.assertEqual(third["history"],[])
        fixed=row(prizes=["0011","0002","0003","0004","0005","0006","007"])
        fourth=Archive(url).sync({"history":[fixed],"live":[fixed]})
        self.assertEqual(fourth["archive_count"],1)
        self.assertEqual(Archive(url).sync({"history":[],"live":[]})["history"][0]["prizes"],fixed["prizes"])
