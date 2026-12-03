"""Regression checks for conservative voice parser; no media, database or external sources."""
import unittest
from kiara3 import capture

class VoiceParser(unittest.TestCase):
    def test_explicit_complete(self):
        for game,phrase,expected in [
            ("rio","primeiro prêmio zero um dois três",[(1,"0123")]),
            ("rio","primeiro prêmio número zero um dois três",[(1,"0123")]),
            ("rio","sétimo prêmio número 062",[(7,"062")]),
            ("look","7º prêmio número: 0062",[(7,"0062")]),
            ("federal","quinto prêmio número 067890",[(5,"067890")]),
            ("rio","primeiro prêmio zero um dois três; sétimo prêmio número 062",[(1,"0123"),(7,"062")]),
            ("rio","sétimo prêmio zero seis dois",[(7,"062")]),
            ("rio","sétimo prêmio número 062; sétimo prêmio número 062",[(7,"062")]),
            ("rio","Primeiro prêmio, 0 1 2 3.",[(1,"0123")]),
        ]:
            with self.subTest(phrase=phrase):
                actual,_=capture.parse_voice_candidates(phrase,game)
                self.assertEqual([(i["position"],i["number"]) for i in actual],expected)
    def test_ambiguous_or_incomplete(self):
        for game,phrase in [
            ("federal","sétimo prêmio número 067890"),("federal","quinto prêmio número 67890"),
            ("rio","sexto prêmio número 062"),("rio","número 062"),("rio","sétimo número 062"),
            ("rio","sétimo prêmio número 062 ou 063"),("rio","sétimo prêmio número 062 063"),
            ("rio","sétimo prêmio número 062; sétimo prêmio número 063"),
            ("rio","não é o sétimo prêmio número 062"),("rio","sétimo prêmio número 062? 063"),
            ("rio","não é o primeiro prêmio 0123"),("rio","primeiro prêmio 0123 ou 0234"),
            ("rio","primeiro prêmio 0123?"),("rio","primeiro prêmio 0123 errado"),
            ("rio","primeiro prêmio 0123; sétimo prêmio"),
        ]:
            with self.subTest(phrase=phrase):
                with self.assertRaises(capture.CaptureError):capture.parse_voice_candidates(phrase,game)
    def test_ocr_preserved(self):
        self.assertEqual(capture.parse_candidates("primeiro prêmio 0123","rio")[0],[{"position":1,"number":"0123"}])
if __name__=="__main__":unittest.main()
