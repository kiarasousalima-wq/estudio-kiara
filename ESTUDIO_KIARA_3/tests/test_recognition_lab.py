"""Recognition rehearsal reports must never be promoted to draw results."""
import base64
import importlib.util
import io
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

from kiara3 import capture
try:
    from kiara3 import recognition_lab
except ImportError:
    recognition_lab = None

PNG = b'\x89PNG\r\n\x1a\n' + b'fixture'
WAV = b'RIFF\x04\x00\x00\x00WAVE'


class RecognitionLabTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(recognition_lab, 'recognition_lab module is required')

    def request(self, kind='ocr', raw=PNG, **extra):
        return {'kind': kind, 'payload': base64.b64encode(raw).decode(), **extra}

    def engine(self, text):
        return {'text': text, 'engine': 'test double', 'warnings': []}

    def test_reports_exact_comparison_preserving_leading_zero_without_storage(self):
        with patch.object(capture, 'scan_image', return_value=self.engine('1º premio 0001\n2º premio 0123')):
            result = recognition_lab.run_test(self.request(expected=[{'position': 1, 'number': '0001'}, {'position': 2, 'number': '0123'}]))
        self.assertTrue(result['comparison']['pass'])
        self.assertEqual(result['comparison']['matched'], [{'position': 1, 'number': '0001'}, {'position': 2, 'number': '0123'}])
        self.assertEqual(result['prizes'], result['comparison']['matched'])
        self.assertTrue(result['parsed'])
        self.assertFalse(result['evidence']['live_validated'])
        self.assertTrue(result['evidence']['local_only'])
        self.assertEqual(result['evidence']['media_bytes'], len(PNG))
        self.assertNotIn('saved', result)
        self.assertNotIn('payload', result)
        self.assertGreaterEqual(result['timing']['total_ms'], 0)

    def test_without_ground_truth_has_no_pass_claim(self):
        with patch.object(capture, 'transcribe_audio', return_value=self.engine('Primeiro prêmio zero zero zero um')):
            result = recognition_lab.run_test(self.request('voice', WAV))
        self.assertIsNone(result['comparison'])
        self.assertEqual(result['prizes'], [{'position': 1, 'number': '0001'}])
        self.assertEqual(result['kind'], 'voice')

    def test_mismatch_reports_missing_and_unexpected_at_same_position(self):
        with patch.object(capture, 'scan_image', return_value=self.engine('1º premio 9999\n3º premio 0333')):
            result = recognition_lab.run_test(self.request(expected=[{'position': 1, 'number': '0001'}, {'position': 2, 'number': '0123'}]))
        self.assertFalse(result['comparison']['pass'])
        self.assertEqual(result['comparison']['matched'], [])
        self.assertEqual(result['comparison']['missing'], [{'position': 1, 'number': '0001'}, {'position': 2, 'number': '0123'}])
        self.assertEqual(result['comparison']['unexpected'], [{'position': 1, 'number': '9999'}, {'position': 3, 'number': '0333'}])

    def test_unparseable_text_is_retained_as_failed_evidence(self):
        with patch.object(capture, 'scan_image', return_value=self.engine('Nada reconhecível aqui')):
            result = recognition_lab.run_test(self.request(expected=[{'position': 1, 'number': '0001'}]))
        self.assertFalse(result['parsed'])
        self.assertFalse(result['comparison']['pass'])
        self.assertEqual(result['prizes'], [])
        self.assertIn('Nada', result['text'])
        self.assertTrue(result['parse_error'])

    def test_validates_shape_expected_game_and_media_before_engine(self):
        invalid = [None, [], {}, self.request('image'), self.request(game='unknown'),
                   self.request(raw=b'not PNG'), self.request('voice', PNG),
                   self.request(expected=[]), self.request(expected='1:0001'),
                   self.request(expected=[{'position': True, 'number': '0001'}]),
                   self.request(expected=[{'position': 1, 'number': 1}]),
                   self.request(expected=[{'position': 1, 'number': '12'}]),
                   self.request(expected=[{'position': 1, 'number': '0001'}, {'position': 1, 'number': '0001'}]),
                   self.request(game='federal', expected=[{'position': 6, 'number': '000001'}]),
                   {'kind': 'ocr', 'payload': '%%%%'},
                   self.request(raw=b'\x89PNG\r\n\x1a\n'+b'x' * capture.MAX_MEDIA_BYTES)]
        with patch.object(capture, 'scan_image', side_effect=AssertionError('must validate first')), patch.object(capture, 'transcribe_audio', side_effect=AssertionError('must validate first')):
            for request in invalid:
                with self.subTest(request=str(request)[:80]), self.assertRaises(capture.CaptureError):
                    recognition_lab.run_test(request)

    def test_voice_missing_model_keeps_existing_installer_instruction(self):
        with patch.object(capture, 'model_files_ok', return_value=False):
            with self.assertRaisesRegex(capture.CaptureError, 'INSTALAR_CAPTURA.bat voz'):
                recognition_lab.run_test(self.request('voice', WAV))

    def test_federal_expected_keeps_six_digits(self):
        with patch.object(capture, 'scan_image', return_value=self.engine('2º premio 000123')):
            result = recognition_lab.run_test(self.request(game='federal', expected=[{'position': 2, 'number': '000123'}]))
        self.assertTrue(result['comparison']['pass'])

    @unittest.skipUnless(capture.tesseract_path() and importlib.util.find_spec('PIL'), 'optional OCR engines unavailable')
    def test_real_local_png_ocr_comparison(self):
        from PIL import Image, ImageDraw, ImageFont
        paths = [Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'), Path('C:/Windows/Fonts/arial.ttf')]
        font_path = next((p for p in paths if p.is_file()), None)
        if font_path is None:
            self.skipTest('OCR fixture font unavailable')
        image = Image.new('RGB', (1000, 300), 'white')
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(str(font_path), 54)
        draw.text((40, 25), '1 premio: 0001', fill='black', font=font)
        draw.text((40, 125), '2 premio: 0123', fill='black', font=font)
        data = io.BytesIO()
        image.save(data, format='PNG')
        result = recognition_lab.run_test(self.request(raw=data.getvalue(), expected=[{'position': 1, 'number': '0001'}, {'position': 2, 'number': '0123'}]))
        self.assertTrue(result['comparison']['pass'], result)
        self.assertEqual(result['engine'], 'Tesseract local')
        self.assertFalse(result['evidence']['live_validated'])

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    def test_browser_expected_input_validates_exact_numbers(self):
        script = """
const assert=require('node:assert/strict');
const {parseExpected}=require('./kiara3/static/recognition_lab.js');
assert.equal(parseExpected('', 'rio'),undefined);
assert.deepEqual(parseExpected('1:0001,2:0123', 'rio'),[{position:1,number:'0001'},{position:2,number:'0123'}]);
assert.deepEqual(parseExpected('2:000123', 'federal'),[{position:2,number:'000123'}]);
assert.deepEqual(parseExpected('7:558', 'look'),[{position:7,number:'558'}]);
for(const value of ['1:1','1:0001,1:0002','8:1234','1:0001 junk',',','1:0001,']) assert.throws(()=>parseExpected(value,'rio'));
assert.throws(()=>parseExpected('6:000001','federal'));
"""
        subprocess.run(['node', '-e', script], cwd=Path(__file__).resolve().parents[1], capture_output=True, check=True)


if __name__ == '__main__':
    unittest.main()
