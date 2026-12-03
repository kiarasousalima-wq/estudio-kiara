"""Local OCR/voice for browser-authorized capture; only writes provisional prizes.

Adapted from Estúdio Kiara recognition.py/voice_setup.py. Engines are optional;
importing this module neither downloads models nor opens a microphone/screen.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import csv
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata

from .core import TZ, parse_time
from datetime import datetime, timedelta

MAX_MEDIA_BYTES = 8 * 1024 * 1024
MAX_REQUEST_BYTES = ((MAX_MEDIA_BYTES + 2) // 3) * 4 + 4096
MODEL_DIR = Path(os.environ.get("KIARA_WHISPER_MODEL", str(Path(__file__).resolve().parents[1] / "modelos" / "whisper")))
MODEL_REPO = "Systran/faster-whisper-small"
REQUIRED_MODEL_FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
_voice_lock = threading.Lock()
_model = None
_ocr_lock = threading.Lock()


class CaptureError(ValueError):
    """A recoverable capture/recognition error suitable for the local panel."""


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")


ORDINALS = dict(zip(("primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto", "setimo"), range(1, 8)))
DIGITS = dict(zip(("zero", "um", "dois", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove"), "0123456789"))
DIGITS.update({"uma": "1", "duas": "2", "meia": "6"})
# A bare integer is never a position. Require an ordinal marker or "prêmio".
POSITION = re.compile(r"(?<!\w)(?:(?P<word>primeiro|segundo|terceiro|quarto|quinto|sexto|setimo)\b(?:[\s,]*premio)?|(?P<num>[1-7])\s*(?:[º°ª](?:\s*premio)?|[o.]?\s*premio))\s*[:=,;\-–]?\s*", re.I)


def parse_candidates(text, game):
    """Read explicit positions and exact digits; never infer prize order/zeros.

    Speech should announce digits individually ("primeiro prêmio zero um dois
    três"). Unknown words, conflicting readings and truncated numbers are not
    silently interpreted as valid results.
    """
    if game not in {"rio", "look", "federal"}:
        raise CaptureError("Modalidade da extração inválida.")
    clean = normalize(text)
    matches = list(POSITION.finditer(clean))
    found, warnings = {}, []
    for index, match in enumerate(matches):
        position = ORDINALS[match["word"]] if match["word"] else int(match["num"])
        if game == "federal" and position > 5:
            warnings.append("A Federal usa somente primeiro a quinto prêmio.")
            continue
        tail = clean[match.end():matches[index + 1].start() if index + 1 < len(matches) else len(clean)]
        tail = tail.lstrip(" .,:;=-–")
        # Stop at the end of the result row or a sentence. Adjacent digits may
        # be separated by spaces/commas in a spoken transcription.
        tail = re.split(r"[\n.!?;]", tail, maxsplit=1)[0].strip()
        tokens = re.findall(r"[a-z]+|[0-9]+", tail)
        numeric = []
        for token in tokens:
            if token in DIGITS:
                numeric.append(DIGITS[token])
            elif re.fullmatch(r"[0-9]+", token):
                numeric.append(token)
            else:
                break
        number = "".join(numeric)
        lengths = {6} if game == "federal" else ({3, 4} if position == 7 else {4})
        if len(number) not in lengths:
            warnings.append(f"{position}º prêmio sem número completo e inequívoco; anuncie os algarismos individualmente.")
            continue
        if position in found and found[position] != number:
            raise CaptureError(f"Leituras divergentes para o {position}º prêmio no mesmo trecho; confira a origem.")
        found[position] = number
    if not found:
        raise CaptureError("Nenhum prêmio com posição explícita e número completo. Use ‘primeiro prêmio zero um dois três’." + (" " + " ".join(dict.fromkeys(warnings)) if warnings else ""))
    return [{"position": p, "number": n} for p, n in sorted(found.items())], list(dict.fromkeys(warnings))



def parse_voice_candidates(text, game):
    """Accept only explicit, complete, unambiguous spoken prize labels.

    Voice recognition is provisional. A correction, question, alternative,
    truncated number or unclear context must not become a result.
    OCR keeps its original parser and policy.
    """
    clean = normalize(text).strip()
    matches = list(POSITION.finditer(clean))
    if not matches:
        raise CaptureError("Sem posição de prêmio explícita na fala.")
    if clean[:matches[0].start()].strip(" \t\r\n.,;:!-–"):
        raise CaptureError("Contexto da fala não confirmado; confira o anúncio.")
    rows = []
    for index, match in enumerate(matches):
        if "premio" not in match.group():
            raise CaptureError("Posição sem a palavra prêmio; confira o anúncio.")
        position = ORDINALS[match["word"]] if match["word"] else int(match["num"])
        end = matches[index+1].start() if index+1 < len(matches) else len(clean)
        tail = clean[match.end():end].strip()
        tail = re.sub(r"^numero\b\s*[:=,]?\s*", "", tail, count=1)
        # No guessing from a question, correction, uncertain phrase or alternatives.
        if "?" in tail or not re.fullmatch(r"[a-z0-9]+(?:[ \t,]+[a-z0-9]+)*[ \t\r\n.,;:!]*", tail):
            raise CaptureError("Número anunciado ambíguo ou incompleto.")
        words = re.findall(r"[a-z]+|[0-9]+", tail)
        digits = []
        for word in words:
            if word in DIGITS:
                digits.append(DIGITS[word])
            elif re.fullmatch(r"[0-9]+", word):
                digits.append(word)
            else:
                raise CaptureError("Fala contém alternativas ou palavras não confirmadas.")
        number = "".join(digits)
        lengths = {6} if game == "federal" else ({3, 4} if position == 7 else {4})
        if len(number) not in lengths or (game == "federal" and position > 5):
            raise CaptureError("Posição ou quantidade de algarismos inválida.")
        rows.append(f"{position}º premio {number}")
    return parse_candidates("; ".join(rows), game)


def tesseract_path():
    found = shutil.which("tesseract")
    if found:
        return found
    for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if root:
            path = Path(root) / "Tesseract-OCR" / "tesseract.exe"
            if path.is_file():
                return str(path)
    return None


def model_files_ok(path=MODEL_DIR):
    return all((Path(path) / name).is_file() and (Path(path) / name).stat().st_size > 0 for name in REQUIRED_MODEL_FILES)


def capture_status():
    pillow = importlib.util.find_spec("PIL") is not None
    whisper = importlib.util.find_spec("faster_whisper") is not None
    tesseract = tesseract_path()
    local = model_files_ok()
    return {
        "image": {"ready": bool(pillow and tesseract), "engine": "Tesseract local", "pillow": pillow, "tesseract": bool(tesseract),
                  "detail": "OCR disponível." if pillow and tesseract else "Execute INSTALAR_CAPTURA.bat e instale Tesseract OCR no Windows."},
        "audio": {"ready": bool(whisper and local), "engine": "Faster Whisper local", "package": whisper, "model_files": local,
                  "validated": False, "detail": "Modelo local disponível; qualidade da voz ainda exige validação com a transmissão real." if whisper and local else "Voz não validada: execute INSTALAR_CAPTURA.bat voz para instalar o motor e baixar o modelo local."},
        "provisional_only": True, "max_media_bytes": MAX_MEDIA_BYTES,
    }


def decode_payload(payload):
    if not isinstance(payload, str) or not payload or len(payload) > ((MAX_MEDIA_BYTES + 2) // 3) * 4:
        raise CaptureError("Envie mídia base64 com até 8 MiB, sem cabeçalho data URL.")
    try:
        raw = base64.b64decode(payload, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise CaptureError("Conteúdo base64 inválido.") from exc
    if not raw or len(raw) > MAX_MEDIA_BYTES:
        raise CaptureError("Mídia vazia ou acima de 8 MiB.")
    return raw


def scan_image(raw):
    if not importlib.util.find_spec("PIL"):
        raise CaptureError("OCR indisponível: instale Pillow com requirements-capture.txt.")
    engine = tesseract_path()
    if not engine:
        raise CaptureError("Tesseract OCR não encontrado. Instale o aplicativo Tesseract e reinicie o painel.")
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != "PNG" or image.width * image.height > 8_000_000:
                raise CaptureError("O quadro deve ser PNG com até 8 megapixels.")
            image.load()
            clean = ImageOps.autocontrast(ImageOps.grayscale(image))
            if clean.height < 100:
                clean = clean.resize((clean.width * 2, clean.height * 2))
            buf = io.BytesIO()
            clean.save(buf, format="PNG")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise CaptureError("Quadro PNG inválido.") from exc
    if not _ocr_lock.acquire(blocking=False):
        raise CaptureError("OCR ocupado; o próximo quadro será tentado.")
    try:
        result = subprocess.run([engine, "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"], input=buf.getvalue(), capture_output=True, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CaptureError("Falha ou demora excessiva no Tesseract; verifique o recorte.") from exc
    finally:
        _ocr_lock.release()
    lines, rejected = {}, 0
    for row in csv.DictReader(io.StringIO(result.stdout.decode("utf-8", errors="replace")), delimiter="\t"):
        word = (row.get("text") or "").strip()
        if word:
            key = tuple(row.get(k) for k in ("block_num", "par_num", "line_num"))
            lines.setdefault(key, []).append((word, float(row.get("conf", "-1"))))
    text = []
    for words in lines.values():
        if min(score for _, score in words) < 60:
            rejected += 1
        else:
            text.append(" ".join(word for word, _ in words))
    if not text:
        raise CaptureError("OCR sem leitura confiável. Recorte somente a tabela de prêmios e aumente o vídeo.")
    recognized = "\n".join(text)
    # Tesseract/eng reads the tiny ordinal glyph as o/0, and 1 as l. Correct
    # only the explicit label immediately before "premio", never result digits.
    recognized = re.sub(r"(?im)(?<!\w)[1lI][o0º°](?=\s+pr[eê]mio\b)", "1º", recognized)
    recognized = re.sub(r"(?im)(?<!\w)([2-7])[o0](?=\s+pr[eê]mio\b)", r"\1º", recognized)
    return {"text": recognized, "engine": "Tesseract local", "warnings": [f"{rejected} linha(s) ignoradas por baixa confiança."] if rejected else []}


def transcribe_audio(raw):
    global _model
    status = capture_status()["audio"]
    if not status["ready"]:
        raise CaptureError(status["detail"])
    if not (raw.startswith(b"RIFF") and raw[8:12] == b"WAVE" or raw.startswith(b"\x1aE\xdf\xa3")):
        raise CaptureError("Áudio deve ser WebM do navegador ou WAV.")
    if not _voice_lock.acquire(blocking=False):
        raise CaptureError("Motor de voz ocupado; aguarde o próximo trecho.")
    try:
        from faster_whisper import WhisperModel
        import av
        import numpy as np
        # Decode once with the local PyAV engine. Pass bounded mono PCM directly
        # to Whisper, avoiding a second version-dependent decode.
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        pcm_frames = []
        sample_count = 0
        def collect(frames):
            nonlocal sample_count
            for frame in frames:
                chunk = frame.to_ndarray().reshape(-1)
                sample_count += len(chunk)
                if sample_count > 30 * 16000:
                    raise CaptureError("Use trechos de áudio com até 30 segundos.")
                pcm_frames.append(chunk)
        with av.open(io.BytesIO(raw)) as media:
            audio = next((s for s in media.streams if s.type == "audio"), None)
            if audio is None:
                raise CaptureError("O trecho não contém áudio.")
            duration = 0
            for frame in media.decode(audio):
                duration += frame.samples / frame.sample_rate
                if duration > 30:
                    raise CaptureError("Use trechos de áudio com até 30 segundos.")
                collect(resampler.resample(frame))
            if duration <= 0:
                raise CaptureError("Trecho de áudio vazio.")
            collect(resampler.resample(None))
        if not pcm_frames or not sample_count:
            raise CaptureError("Trecho de áudio vazio.")
        samples = np.concatenate(pcm_frames).astype(np.float32) / 32768.0
        if _model is None:
            _model = WhisperModel(str(MODEL_DIR), device="cpu", compute_type="int8", local_files_only=True, cpu_threads=2)
        segments, _ = _model.transcribe(samples, language="pt", beam_size=1, condition_on_previous_text=False, vad_filter=True, temperature=0)
        text = " ".join(s.text.strip() for s in segments)
    except CaptureError:
        raise
    except Exception as exc:
        raise CaptureError("Falha no motor de voz local: " + type(exc).__name__ + ". Verifique o modelo e o áudio compartilhado.") from exc
    finally:
        _voice_lock.release()
    return {"text": text, "engine": "Faster Whisper local", "warnings": []}


def process_capture(store, event_id, kind, raw, source):
    """Recognize real media and write each explicit prize via add_provisional.

    No call to add_observation, publishing, or confirmation is made here.
    Reject event/date/window errors before running costly local engines.
    """
    if kind not in {"image", "audio"}:
        raise CaptureError("Tipo de captura inválido: use image ou audio; texto não é captura real.")
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_MEDIA_BYTES:
        raise CaptureError("Mídia vazia, inválida ou acima de 8 MiB.")
    if not isinstance(source, str) or not 3 <= len(source.strip()) <= 90:
        raise CaptureError("Identifique a aba/janela de origem com 3 a 90 caracteres.")
    if not isinstance(event_id, str) or not event_id:
        raise CaptureError("Selecione a modalidade e a extração antes da captura.")
    event = next((e for e in store.events(limit=None) if e["id"] == event_id), None)
    if event is None:
        raise CaptureError("Extração não encontrada.")
    now, draw = datetime.now(TZ), parse_time(event["draw_at"])
    if draw.date() != now.date():
        raise CaptureError("A captura só registra na extração selecionada de hoje; selecione novamente ao mudar a data.")
    if event.get("canceled_at"):
        raise CaptureError("Extração cancelada; selecione uma extração vigente.")
    if not draw - timedelta(minutes=10) <= now < draw + timedelta(minutes=90):
        raise CaptureError("Captura fora da janela da extração: 10 minutos antes até 90 minutos depois.")
    result = scan_image(raw) if kind == "image" else transcribe_audio(raw)
    parser = parse_voice_candidates if kind == "audio" else parse_candidates
    items, warnings = parser(result["text"], event["game"])
    origin = ("OCR" if kind == "image" else "Voz") + " · " + source.strip()
    saved, errors = [], []
    confirmed_count = event.get("verification", {}).get("confirmed_count", 0)
    for item in items:
        if item["position"] <= confirmed_count:
            errors.append(f"{item['position']}º prêmio já confirmado pelas fontes; preservado.")
            continue
        try:
            saved.append(store.add_provisional(event_id, item["position"], item["number"], origin))
        except ValueError as exc:
            errors.append(str(exc))
    if not saved:
        raise CaptureError("Nenhum prêmio registrado: " + "; ".join(errors))
    return {**result, "event_id": event_id, "game": event["game"], "draw_at": event["draw_at"],
            "candidates": items, "saved": saved, "warnings": result.get("warnings", []) + warnings + errors,
            "provisional_only": True, "source": origin}


def install_model(target=MODEL_DIR):
    """Explicit optional download, staged so a partial download is never ready."""
    target = Path(target)
    if model_files_ok(target):
        return "Modelo local já instalado. Voz ainda requer teste com transmissão real."
    if target.exists() and any(target.iterdir()):
        raise CaptureError("Modelo parcial encontrado; preserve essa pasta em outro local antes de instalar novamente.")
    from faster_whisper.utils import download_model
    from faster_whisper import WhisperModel
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".whisper-stage-", dir=target.parent) as temp:
        stage = Path(temp) / "model"
        download_model(MODEL_REPO, output_dir=str(stage), local_files_only=False)
        if not model_files_ok(stage):
            raise CaptureError("Download incompleto; modelo não foi ativado.")
        # Validate the actual CTranslate2 model before promoting the download.
        WhisperModel(str(stage), device="cpu", compute_type="int8", local_files_only=True, cpu_threads=2)
        if target.exists():
            target.rmdir()
        stage.rename(target)
    return "Modelo instalado e carregado. Reconhecimento de fala ainda precisa de ensaio com áudio real."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-model", action="store_true", help="Baixa explicitamente o modelo opcional de voz (~500 MB).")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    if args.install_model:
        try:
            print(install_model())
        except Exception as exc:
            print("Falha ao instalar voz:", str(exc))
            return 1
    print(json.dumps(capture_status(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
