"""Synthetic media only. Verify actual PyAV conversion; no production model or data."""
import io, json, subprocess, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
import numpy as np
import av
from kiara3 import capture
from faster_whisper.audio import decode_audio

class Recorder:
    def __init__(self): self.samples=None
    def transcribe(self, samples, **kw):
        assert isinstance(samples,np.ndarray) and samples.dtype==np.float32
        assert samples.ndim==1 and np.isfinite(samples).all()
        assert kw["beam_size"]==1 and kw["language"]=="pt"
        self.samples=samples
        return [],None

def wav(seconds=1,rate=48000,channels=2):
    t=np.arange(int(seconds*rate))/rate
    values=np.round(np.sin(2*np.pi*440*t)*10000).astype("<i2")
    stream=io.BytesIO()
    with wave.open(stream,"wb") as w:
        w.setnchannels(channels);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(np.repeat(values,channels).tobytes())
    return stream.getvalue()

class PCM(unittest.TestCase):
    def check_media(self,raw):
        recorder=Recorder()
        with patch.object(capture,"capture_status",return_value={"audio":{"ready":True}}),patch.object(capture,"_model",recorder):
            self.assertEqual(capture.transcribe_audio(raw)["text"],"")
        self.assertGreater(len(recorder.samples),15000);self.assertLess(len(recorder.samples),17000)
        self.assertLessEqual(np.max(np.abs(recorder.samples)),1)
        try:
            legacy=decode_audio(io.BytesIO(raw))
            self.assertEqual(len(legacy),len(recorder.samples))
            self.assertTrue(np.allclose(legacy,recorder.samples,atol=1/32768))
            print("legacy decoder compatible:",av.__version__,flush=True)
        except TypeError as exc:
            if "metadata_errors" not in str(exc):raise
            print("legacy decoder incompatible:",av.__version__,type(exc).__name__,flush=True)
    def test_wav_stereo(self): self.check_media(wav())
    def test_wav_mono(self): self.check_media(wav(rate=22050,channels=1))
    def test_webm(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.webm"
            subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-c:a","libopus",str(p)],input=wav(),check=True)
            self.check_media(p.read_bytes())
    def test_reject_too_long(self):
        recorder=Recorder()
        with patch.object(capture,"capture_status",return_value={"audio":{"ready":True}}),patch.object(capture,"_model",recorder):
            with self.assertRaises(capture.CaptureError):capture.transcribe_audio(wav(31,16000,1))
        self.assertIsNone(recorder.samples)
        self.assertTrue(capture._voice_lock.acquire(blocking=False));capture._voice_lock.release()
    def test_invalid(self):
        with patch.object(capture,"capture_status",return_value={"audio":{"ready":True}}):
            with self.assertRaises(capture.CaptureError):capture.transcribe_audio(b"invalid")

if __name__=="__main__":unittest.main(verbosity=2)
