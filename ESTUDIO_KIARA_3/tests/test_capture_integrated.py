import base64
from datetime import datetime, timedelta
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from kiara3 import capture
from kiara3.core import TZ
from kiara3.storage import Store


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "kiara.sqlite3")
        self.now = datetime.now(TZ)
        self.event_id = self.store.add_event("rio", self.now.isoformat(), "Rio teste captura")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def result(self, text):
        return {"text": text, "engine": "engine test double", "warnings": []}

    def test_positions_spoken_digits_and_leading_zero_are_preserved(self):
        rows, warnings = capture.parse_candidates("Transmissão autorizada. Primeiro prêmio zero zero um dois.\nSétimo prêmio cinco cinco oito.", "rio")
        self.assertEqual(rows, [{"position": 1, "number": "0012"}, {"position": 7, "number": "558"}])
        self.assertEqual(warnings, [])
        self.assertEqual(capture.parse_candidates("2º prêmio: 000123", "federal")[0], [{"position": 2, "number": "000123"}])
        self.assertEqual(capture.parse_candidates("Primeiro, prêmio, 0, 0, 0, 1. Segundo, prêmio, 0, 1, 2, 3.", "rio")[0],
                         [{"position": 1, "number": "0001"}, {"position": 2, "number": "0123"}])

    def test_all_seven_explicit_positions_and_numeric_ordinals(self):
        text = "\n".join(f"{p}º prêmio: {p:04d}" for p in range(1, 8))
        rows, _ = capture.parse_candidates(text, "look")
        self.assertEqual([r["position"] for r in rows], list(range(1, 8)))
        self.assertEqual(rows[-1]["number"], "0007")

    def test_parser_never_infers_position_or_missing_zeros(self):
        for text in ("0012 5523 6612", "primeiro prêmio doze", "1º prêmio 12", "1 0012", "sexto prêmio 0012"):
            with self.subTest(text=text), self.assertRaises(capture.CaptureError):
                capture.parse_candidates(text, "federal" if text.startswith("sexto") else "rio")
        with self.assertRaisesRegex(capture.CaptureError, "divergentes"):
            capture.parse_candidates("1º prêmio 0012\n1º prêmio 0099", "rio")

    def test_base64_and_media_validation(self):
        self.assertEqual(capture.decode_payload(base64.b64encode(b"png").decode()), b"png")
        for value in (None, "", "%%%%", "data:image/png;base64,YQ=="):
            with self.subTest(value=value), self.assertRaises(capture.CaptureError):
                capture.decode_payload(value)
        with self.assertRaisesRegex(capture.CaptureError, "texto não"):
            capture.process_capture(self.store, self.event_id, "text", b"1 premio 0012", "teste")

    def test_real_pipeline_uses_only_provisional_storage_and_tracks_origin(self):
        with patch.object(capture, "scan_image", return_value=self.result("1º prêmio: 0012\n7º prêmio: 558")), patch.object(self.store, "add_observation", side_effect=AssertionError("capture must not confirm")):
            result = capture.process_capture(self.store, self.event_id, "image", b"test-double PNG", "aba oficial")
        event = self.store.events()[0]
        self.assertTrue(result["provisional_only"])
        self.assertIsNone(event["confirmed_at"])
        self.assertEqual(event["verification"]["sources"], [])
        self.assertEqual(event["provisional"][0]["value"], "0012")
        self.assertEqual(event["provisional"][6]["value"], "558")
        self.assertEqual(event["provisional"][0]["source"], "OCR · aba oficial")

    def test_voice_engine_contract_records_individual_prize(self):
        with patch.object(capture, "transcribe_audio", return_value=self.result("Terceiro prêmio zero três quatro cinco")):
            result = capture.process_capture(self.store, self.event_id, "audio", b"test-double audio", "canal oficial")
        self.assertEqual(result["saved"][0]["position"], 3)
        self.assertEqual(result["saved"][0]["value"], "0345")
        self.assertEqual(result["source"], "Voz · canal oficial")

    def test_confirmed_first_five_are_preserved_and_six_seven_can_continue(self):
        values = ["0001", "0002", "0003", "0004", "0005"]
        self.store.add_observation(self.event_id, "fonte-a", "automatico", values)
        self.store.add_observation(self.event_id, "fonte-b", "automatico", values)
        with patch.object(capture, "scan_image", return_value=self.result("1º prêmio 9999\n6º prêmio 0012\n7º prêmio 558")):
            result = capture.process_capture(self.store, self.event_id, "image", b"test-double PNG", "aba oficial")
        event = self.store.events()[0]
        self.assertEqual(event["verification"]["prizes"], values)
        self.assertEqual([r["position"] for r in result["saved"]], [6, 7])
        self.assertIsNone(event["provisional"][0])
        self.assertTrue(any("já confirmado" in w for w in result["warnings"]))

    def test_wrong_date_canceled_and_outside_window_rejected_before_engine(self):
        yesterday = self.store.add_event("rio", (self.now - timedelta(days=1)).isoformat(), "ontem")
        later = self.store.add_event("rio", (self.now + timedelta(hours=4)).isoformat(), "mais tarde")
        self.store.set_event_canceled(self.event_id, True, "Cancelamento de teste")
        with patch.object(capture, "scan_image", side_effect=AssertionError("must validate first")):
            for event_id in (yesterday, later, self.event_id, "missing"):
                with self.subTest(event_id=event_id), self.assertRaises(capture.CaptureError):
                    capture.process_capture(self.store, event_id, "image", b"test-double PNG", "aba oficial")

    def test_missing_voice_model_is_explicit_and_never_downloads(self):
        with patch.object(capture, "model_files_ok", return_value=False):
            self.assertFalse(capture.capture_status()["audio"]["ready"])
            with self.assertRaisesRegex(capture.CaptureError, "Voz não validada"):
                capture.transcribe_audio(b"RIFF0000WAVE")

    @unittest.skipUnless(capture.tesseract_path() and importlib.util.find_spec("PIL"), "optional local OCR engines unavailable")
    def test_actual_png_tesseract_and_store_end_to_end(self):
        from PIL import Image, ImageDraw, ImageFont
        fonts = [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("C:/Windows/Fonts/arial.ttf")]
        font_path = next((p for p in fonts if p.is_file()), None)
        if font_path is None:
            self.skipTest("No suitable deterministic OCR fixture font")
        image = Image.new("RGB", (1000, 300), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(str(font_path), 54)
        draw.text((40, 25), "1 premio: 0012", fill="black", font=font)
        draw.text((40, 125), "7 premio: 558", fill="black", font=font)
        output = io.BytesIO()
        image.save(output, format="PNG")
        result = capture.process_capture(self.store, self.event_id, "image", output.getvalue(), "fixture PNG real")
        self.assertEqual([(r["position"], r["value"]) for r in result["saved"]], [(1, "0012"), (7, "558")])
        self.assertIsNone(self.store.events()[0]["confirmed_at"])

    @unittest.skipUnless(os.environ.get("KIARA_CAPTURE_TEST_WAV"), "real voice fixture/model not configured; voice not validated")
    def test_actual_local_voice_and_store_end_to_end(self):
        # Explicit fixture used by maintainers: Portuguese speech announcing
        # first prize 0001 and second prize 0123; no mocked engine in this test.
        raw = Path(os.environ["KIARA_CAPTURE_TEST_WAV"]).read_bytes()
        self.assertTrue(capture.capture_status()["audio"]["ready"])
        result = capture.process_capture(self.store, self.event_id, "audio", raw, "fixture voz sintetica pt")
        self.assertEqual([(r["position"], r["value"]) for r in result["saved"]], [(1, "0001"), (2, "0123")])
        self.assertIsNone(self.store.events()[0]["confirmed_at"])

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_browser_automatic_target_never_crosses_game_or_date(self):
        script = r"""
const assert = require('node:assert/strict');
const {chooseActive,cropRect,pcmWav} = require('./kiara3/static/capture.js');
const now='2026-11-28T11:10:00-03:00';
const anchor={game:'rio',day:'2026-11-28'};
const e=(id,game,draw_at,more={})=>({id,game,draw_at,...more});
const state={now,events:[e('old','rio','2026-11-27T11:00:00-03:00'),e('look','look','2026-11-28T11:00:00-03:00'),e('rio','rio','2026-11-28T11:00:00-03:00',{confirmed_at:now,verification:{confirmed_count:5}})]};
assert.equal(chooseActive(state,anchor).id,'rio');
assert.equal(chooseActive({...state,now:'2026-11-29T00:00:00-03:00'},anchor),null);
assert.equal(chooseActive({...state,events:state.events.slice(0,2)},anchor),null);
assert.deepEqual(cropRect(1000,500,[10,20,50,60]),[100,100,500,300]);
assert.throws(()=>cropRect(1000,500,[80,0,50,100]));
const wav=pcmWav(new Float32Array([0,-1,1]),16000);
assert.equal(wav.size,50);
wav.arrayBuffer().then(bytes=>{
  const view=new DataView(bytes);
  assert.equal(Buffer.from(bytes).subarray(0,4).toString(),'RIFF');
  assert.equal(view.getUint32(24,true),16000);
  assert.equal(view.getInt16(46,true),-32768);
  assert.equal(view.getInt16(48,true),32767);
}).catch(error=>{console.error(error);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script], cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
