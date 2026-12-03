"""Local media rehearsals: recognition evidence only, without draw/storage access."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
from time import perf_counter

from . import capture


def _expected_items(value, game):
    if value is None:
        return None
    if not isinstance(value, list) or not 1 <= len(value) <= (5 if game == 'federal' else 7):
        raise capture.CaptureError('Esperado deve conter de 1 a 5 (Federal) ou 7 prêmios; omita para testar sem gabarito.')
    result, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise capture.CaptureError('Cada prêmio esperado precisa de position e number.')
        position, number = item.get('position'), item.get('number')
        if type(position) is not int or not 1 <= position <= (5 if game == 'federal' else 7) or position in seen:
            raise capture.CaptureError('Posição esperada inválida ou repetida.')
        lengths = {6} if game == 'federal' else ({3, 4} if position == 7 else {4})
        if not isinstance(number, str) or len(number) not in lengths or not re.fullmatch(r'[0-9]+', number):
            raise capture.CaptureError('Número esperado deve ser texto com todos os algarismos, incluindo os zeros iniciais.')
        seen.add(position)
        result.append({'position': position, 'number': number})
    return sorted(result, key=lambda item: item['position'])


def _compare(expected, prizes):
    if expected is None:
        return None
    actual = {(item['position'], item['number']) for item in prizes}
    reference = {(item['position'], item['number']) for item in expected}
    matched = [item for item in expected if (item['position'], item['number']) in actual]
    missing = [item for item in expected if (item['position'], item['number']) not in actual]
    unexpected = [item for item in prizes if (item['position'], item['number']) not in reference]
    return {'expected': expected, 'matched': matched, 'missing': missing,
            'unexpected': unexpected, 'pass': not missing and not unexpected}


def run_test(request):
    """Run real PNG OCR or WAV/WebM voice; compare only against supplied truth.

    ``request`` is JSON with kind ``ocr``/``voice``, base64 ``payload``, optional
    game (rio/look/federal, defaults to rio) and optional nonempty expected list
    of {position: integer, number: exact digit string}. CaptureError is suitable
    for the existing local HTTP error handler. No store or event is consulted.
    """
    started = perf_counter()
    if not isinstance(request, dict):
        raise capture.CaptureError('Envie um objeto JSON com kind e payload.')
    kind, game = request.get('kind'), request.get('game', 'rio')
    if kind not in ('ocr', 'voice'):
        raise capture.CaptureError('Tipo de ensaio inválido: use ocr ou voice com mídia real.')
    if game not in ('rio', 'look', 'federal'):
        raise capture.CaptureError('Modalidade do ensaio inválida.')
    expected = _expected_items(request.get('expected'), game)
    raw = capture.decode_payload(request.get('payload'))
    if kind == 'ocr':
        if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
            raise capture.CaptureError('OCR exige uma imagem PNG real com até 8 MiB e 8 megapixels.')
        media_type = 'image/png'
    else:
        if raw.startswith(b'RIFF') and raw[8:12] == b'WAVE':
            media_type = 'audio/wav'
        elif raw.startswith(b'\x1aE\xdf\xa3'):
            media_type = 'audio/webm'
        else:
            raise capture.CaptureError('Voz exige áudio WAV ou WebM real, até 8 MiB e 30 segundos.')
    recognition_started = perf_counter()
    recognized = capture.scan_image(raw) if kind == 'ocr' else capture.transcribe_audio(raw)
    parse_started = perf_counter()
    parse_error = None
    try:
        parser = capture.parse_voice_candidates if kind == 'voice' else capture.parse_candidates
        prizes, parse_warnings = parser(recognized['text'], game)
    except capture.CaptureError as exc:
        prizes, parse_warnings, parse_error = [], [], str(exc)
    ended = perf_counter()
    return {'kind': kind, 'game': game, 'text': recognized['text'], 'engine': recognized['engine'],
            'parsed': bool(prizes), 'prizes': prizes, 'parse_error': parse_error,
            'warnings': list(recognized.get('warnings', [])) + parse_warnings,
            'comparison': _compare(expected, prizes),
            'timing': {'recognition_ms': round((parse_started - recognition_started) * 1000, 2),
                       'parse_ms': round((ended - parse_started) * 1000, 2),
                       'total_ms': round((ended - started) * 1000, 2)},
            'evidence': {'purpose': 'ensaio local de reconhecimento', 'local_only': True,
                         'live_validated': False, 'media_type': media_type, 'media_bytes': len(raw),
                         'sha256': hashlib.sha256(raw).hexdigest(),
                         'tested_at': datetime.now(timezone.utc).isoformat(),
                         'detail': 'Resultado restrito a esta amostra. Não comprova reconhecimento em transmissões ao vivo.'}}
