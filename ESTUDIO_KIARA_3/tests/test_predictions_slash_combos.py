import unittest

from kiara3.predictions import parse_text


class SlashCombinationParserTests(unittest.TestCase):
    def test_explicit_group_and_tens_combinations_accept_slashes_and_continuations(self):
        for heading, kind, value in (
            ('Terno de grupo', 'terno_grupo', '02-11-22'),
            ('Ternos de grupo', 'terno_grupo', '02-11-22'),
            ('TG', 'terno_grupo', '02-11-22'),
            ('Terno de dezenas', 'terno', '02-11-22'),
            ('Ternos de dezenas', 'terno', '02-11-22'),
            ('Dupla de grupo', 'dupla_grupo', '02-11'),
            ('Duplas de passe', 'dupla_grupo', '02-11'),
            ('Duplas de dezenas', 'dupla', '02-11'),
        ):
            for separator in (' ', '\n', '\n\n'):
                with self.subTest(heading=heading, separator=separator):
                    items = parse_text(heading + ':' + separator + value.replace('-', '/'))
                    self.assertEqual([(i['kind'], i['value']) for i in items], [(kind, value)])

    def test_dates_remain_metadata_with_or_without_combination_context(self):
        for text in (
            '02/11/22',
            'Data: 02/11/22',
            'Roteiro do dia 02/11/22',
            'Terno de dezenas: Data: 02/11/22',
            'Dupla de dezenas: Data: 02/11/22',
            'Ternos de grupo:\nData: 02/11/22',
            'Terno de dezenas: 02/11/2026',
            'Ternos de grupo:\n02/11/2026',
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_text(text), [])
        items = parse_text('Terno de dezenas: 02/11/22. Data: 13/11/26')
        self.assertEqual([(i['kind'], i['value']) for i in items], [('terno', '02-11-22')])

    def test_explicit_milhar_can_equal_a_year_without_importing_date_years(self):
        items = parse_text('Data: 02/11/2026\nMilhares: 2026')
        self.assertEqual([(i['kind'], i['value']) for i in items], [('milhar', '2026')])


if __name__ == '__main__':
    unittest.main()
