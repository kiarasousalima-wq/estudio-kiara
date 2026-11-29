"""Public synthetic examples; no imported narration or private source fixture."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from kiara3.core import TZ
from kiara3.predictions import Predictions, evaluate, extract_pdf, parse_text
from kiara3.storage import Store


class SemanticParserTests(unittest.TestCase):
    def test_animal_block_separates_group_strong_tens_and_derived_hundreds(self):
        items = parse_text('''Roteiro para 21/10/2027. Ano 2027.
O primeiro palpite é o TIGRE DO GRUPO 22.
As dezenas mais fortes são: 85 e 88.
Terno de dezenas: 14 - 39 - 86.
Terno de grupo: 02 - 11 - 22.
As milhares e centena são: 1285 - 7788.
''')
        by_key = {(i['kind'], i['value']): i for i in items}
        self.assertEqual(set(by_key), {
            ('grupo', '22'), ('dezena', '85'), ('dezena', '88'),
            ('terno', '14-39-86'), ('terno_grupo', '02-11-22'),
            ('milhar', '1285'), ('centena', '285'),
            ('milhar', '7788'), ('centena', '788'),
        })
        self.assertEqual(by_key['dezena', '85']['animal'], 'Tigre')
        self.assertEqual(by_key['dezena', '85']['group'], 22)
        self.assertTrue(by_key['centena', '285']['derived'])
        self.assertTrue(by_key['milhar', '1285']['section'])
        self.assertEqual(by_key['milhar', '1285']['section'], by_key['grupo', '22']['section'])

    def test_named_animal_without_group_becomes_group_bet(self):
        items = parse_text('O bicho do primeiro palpite é a ÁGUIA.\nDezenas fortes: 05 e 08.')
        self.assertIn(('grupo', '02'), {(i['kind'], i['value']) for i in items})
        self.assertEqual(items[0]['animal'], 'Águia')

    def test_pdf_text_uses_same_semantic_parser(self):
        from io import BytesIO
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        writer = PdfWriter()
        page = writer.add_blank_page(width=400, height=400)
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                                 NameObject('/Subtype'): NameObject('/Type1'),
                                 NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b'BT /F1 12 Tf 20 350 Td (Duplas de passe: 03-14) Tj ET')
        page[NameObject('/Contents')] = writer._add_object(stream)
        raw = BytesIO()
        writer.write(raw)
        self.assertEqual([(i['kind'], i['value']) for i in extract_pdf(raw.getvalue())], [('dupla_grupo', '03-14')])

    def test_tg_and_pass_pairs_ignore_order_labels_and_do_not_become_tens(self):
        items = parse_text('''Grupos de ternos para hoje:
PRIMEIRO: 01 - TG: 04 - 16 - 25
SEGUNDO: 02 - TG: 03 - 09 - 20

Duplas de passe que estão fortes para hoje,

PRIMEIRO PAR 04 - 23, SEGUNDO PAR 06 - 17.
''')
        self.assertEqual({(i['kind'], i['value']) for i in items}, {
            ('terno_grupo', '04-16-25'), ('terno_grupo', '03-09-20'),
            ('dupla_grupo', '04-23'), ('dupla_grupo', '06-17'),
        })

    def test_dates_years_ordinals_and_soma_label_are_not_predictions(self):
        items = parse_text('''Quinta-feira, 12/11/2026, edição 2026.
Data: 12/11/2026
Às 14:20, no concurso 1234. 01º palpite do dia.
A soma 44 do bicho. Confira os bichos e suas dezenas:
O GALO É 51
O CAMELO É 29
''')
        self.assertEqual({(i['kind'], i['value']) for i in items}, {
            ('dezena', '51'), ('dezena', '29'),
        })
        self.assertEqual(items[0]['animal'], 'Galo')
        self.assertEqual(items[1]['group'], 8)

    def test_multiple_modalities_on_one_narrative_line_and_known_typo(self):
        items = parse_text('As dezenas mais fortes para o CACHORR hoje são 17 e 19, e as milhares são 5217 - 6319.')
        self.assertEqual({(i['kind'], i['value']) for i in items}, {
            ('dezena', '17'), ('dezena', '19'), ('milhar', '5217'), ('milhar', '6319'),
        })
        self.assertTrue(all(i['animal'] == 'Cachorro' for i in items))

    def test_old_simple_inputs_keep_kind_value_contract(self):
        self.assertEqual(parse_text('Milhares: 0001\nCentenas: 001\nDezenas: 01\nDuplas: 01-45\nTernos: 02 33 84'), [
            {'kind': 'milhar', 'value': '0001'}, {'kind': 'centena', 'value': '001'},
            {'kind': 'dezena', 'value': '01'}, {'kind': 'dupla', 'value': '01-45'},
            {'kind': 'terno', 'value': '02-33-84'},
        ])

    def test_singular_milhar_with_centena_and_conjunction_continuation(self):
        items = parse_text('Milhar com centena: 4386\nDezenas:\n01 e 04')
        self.assertEqual([(i['kind'], i['value']) for i in items], [
            ('milhar', '4386'), ('centena', '386'), ('dezena', '01'), ('dezena', '04'),
        ])
        self.assertTrue(items[1]['derived'])

    def test_short_year_date_in_narrative_is_not_a_terno(self):
        self.assertEqual(parse_text('Roteiro em 12/11/26.\n12/11/26'), [])

    def test_animal_introduction_and_several_modalities_in_one_paragraph(self):
        items = parse_text('O palpite é o TIGRE DO GRUPO 22. Dezenas: 85 e 88. Terno de grupo: 02-11-22. Milhares e centena: 1285.')
        self.assertEqual({(i['kind'], i['value']) for i in items}, {
            ('grupo', '22'), ('dezena', '85'), ('dezena', '88'),
            ('terno_grupo', '02-11-22'), ('milhar', '1285'), ('centena', '285'),
        })
        self.assertEqual({i['section'] for i in items}, {'Tigre (grupo 22)'})
        named = parse_text('O bicho é a ÁGUIA. Dezenas: 05 e 08.')
        self.assertIn(('grupo', '02'), {(i['kind'], i['value']) for i in named})

    def test_group_list_heading_and_continuation_stay_group_bets(self):
        for text in ('Grupos: 05 22', 'Grupo: 05\n22', 'Grupos:\n5 e 22\n00 26'):
            with self.subTest(text=text):
                items = parse_text(text)
                self.assertEqual([(i['kind'], i['value']) for i in items], [
                    ('grupo', '05'), ('grupo', '22'),
                ])
                self.assertEqual([(i['animal'], i['group']) for i in items], [
                    ('Cachorro', 5), ('Tigre', 22),
                ])

    def test_group_list_ends_when_a_different_modality_is_labelled(self):
        for text in ('Grupos: 05\n22\nDezenas: 22', 'Grupos: 05 22. Dezenas: 22'):
            with self.subTest(text=text):
                items = parse_text(text)
                self.assertEqual([(i['kind'], i['value']) for i in items], [
                    ('grupo', '05'), ('grupo', '22'), ('dezena', '22'),
                ])

    def test_group_colon_inside_animal_introduction_keeps_one_named_section(self):
        items = parse_text('O primeiro palpite é o TIGRE DO GRUPO: 22.')
        self.assertEqual([(i['kind'], i['value'], i['section']) for i in items], [
            ('grupo', '22', 'Tigre (grupo 22)'),
        ])


class SemanticEvaluationTests(unittest.TestCase):
    def test_group_modalities_use_last_two_digits_including_zero(self):
        items = [
            {'kind': 'grupo', 'value': '25'},
            {'kind': 'dupla_grupo', 'value': '25-05'},
            {'kind': 'terno_grupo', 'value': '25-05-23'},
            {'kind': 'dupla', 'value': '25-05'},
            {'kind': 'grupo', 'value': '18'},
        ]
        result = evaluate(items, ['1800', '2418', '4592', '0102', '5699'], [True] * 5)
        self.assertEqual([i['bingo'] for i in result], [True, True, True, False, False])
        self.assertEqual(result[3]['status'], 'Não saiu')

    def test_incomplete_or_unchecked_prizes_cannot_complete_group_combo(self):
        items = [{'kind': 'dupla_grupo', 'value': '25-05'}]
        self.assertEqual(evaluate(items, ['1800', '2418'], [True, False])[0]['status'], 'Aguardando')
        self.assertFalse(evaluate(items, ['1800', '2418'], [True])[0]['bingo'])


class SemanticStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'predictions.sqlite3')
        self.predictions = Predictions(self.store)
        self.event = self.store.add_event('rio', datetime.now(TZ).isoformat(), 'PT')
        self.store.set_setting('publishing', True)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_semantic_items_round_trip_and_late_registration_stays_ineligible(self):
        items = parse_text('O palpite é a VACA DO GRUPO 25.\nMilhares e centena: 1800\nDuplas de passe: 25-05')
        self.predictions.save(self.event, items)
        self.assertEqual([{k: v for k, v in i.items() if k not in {'status', 'bingo'}} for i in self.predictions.status()[0]['items']], items)
        for source in ('site-a', 'site-b'):
            self.store.add_observation(self.event, source, 'manual', ['1800', '2418', '1234', '5678', '4592'])
        self.store.sync_publications()
        self.assertTrue(self.predictions.status()[0]['bingo'])
        self.predictions.save(self.event, items)
        status = self.predictions.status()[0]
        self.assertTrue(status['late'])
        self.assertFalse(status['bingo'])
        self.assertTrue(all(i['status'] == 'Registrado após o resultado' for i in status['items']))

    def test_invalid_groups_and_repeated_combinations_are_rejected(self):
        for kind, value in [('grupo', '00'), ('grupo', '26'), ('dupla_grupo', '05-05'), ('terno_grupo', '01-02-99')]:
            with self.subTest(kind=kind, value=value), self.assertRaises(ValueError):
                self.predictions.save(self.event, [{'kind': kind, 'value': value}])
