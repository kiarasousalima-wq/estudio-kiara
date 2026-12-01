from datetime import datetime
import unittest
from feed import project
from kiara3.core import TZ

NOW=datetime(2026,12,1,14,0,tzinfo=TZ)
PRIZES=["00001","00002","00003","00004","00005"]
def bl(prizes=PRIZES,contest=123,date="29/11/26"):
    return f"<h1>Loteria Federal {contest} – Resultado de {date} (domingo)</h1><h2>Resultado da Loteria Federal {contest}</h2>"+ "".join(f"<div><b>{i}º Prêmio</b><strong>{v}</strong><span>R$ 100,00</span></div>" for i,v in enumerate(prizes,1))+"<h3>Próximo sorteio</h3>"
def rf(prizes=PRIZES,contest=123,date="29/11/2026"):
    return f"<h1>Resultado da Loteria Federal: Concurso {contest}</h1><div>{date} Concurso {contest}</div><table><tr><th>Destino</th><th>Bilhete</th><th>Prêmio</th></tr>"+ "".join(f"<tr><td>{i}º</td><td>{v}</td><td>R$ 100,00</td></tr>" for i,v in enumerate(prizes,1))+"</table><p>Os sorteios</p>"
def data(left=None,right=None):
    return {("bicholoterias","federal"):bl() if left is None else left,("resultadofacil","federal"):rf() if right is None else right}
class FederalTests(unittest.TestCase):
    def test_matching_mirrors(self):
        row=project(NOW,data())["live"][0]
        self.assertEqual(row["prizes"],PRIZES)
        self.assertEqual(row["sources"],["Bicho Loterias","Resultado Fácil"])
        self.assertIn("não oficiais",row["status"])
    def test_conflict(self):
        self.assertEqual(project(NOW,data(right=rf(PRIZES[:4]+["99999"])))["live"],[])
    def test_different_contest(self):
        self.assertEqual(project(NOW,data(right=rf(contest=124)))["live"],[])
    def test_missing_source(self):
        self.assertEqual(project(NOW,{("resultadofacil","federal"):rf()})["live"],[])
    def test_different_date(self):
        self.assertEqual(project(NOW,data(right=rf(date="25/11/2026")))["live"],[])
    def test_future(self):
        self.assertEqual(project(NOW,data(bl(date="02/12/26"),rf(date="02/12/2026")))["live"],[])
    def test_invalid_number(self):
        self.assertEqual(project(NOW,data(bl(["1234"]+PRIZES[1:]),rf(["1234"]+PRIZES[1:])))["live"],[])
    def test_official_preferred(self):
        d=data();d[("caixa_federal","federal")]={"tipoJogo":"LOTERIA_FEDERAL","numero":123,"dataApuracao":"29/11/2026","listaDezenas":PRIZES}
        self.assertEqual(project(NOW,d)["live"][0]["sources"],["CAIXA"])
    def test_duplicate_position_rejected(self):
        self.assertEqual(project(NOW,data(left=bl().replace("5º Prêmio","4º Prêmio")))["live"],[])
