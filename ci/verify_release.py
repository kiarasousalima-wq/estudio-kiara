"""Validate the public release against the committed source."""
from pathlib import Path
import hashlib
import json
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
meta = json.loads((ROOT / 'publicacao' / 'LATEST.json').read_text(encoding='utf-8'))
seq = meta.get('sequence')
assert type(seq) is int and seq >= 1, 'Invalid sequence'
expected = meta.get('sha256', '')
assert isinstance(expected, str) and re.fullmatch(r'[0-9a-f]{64}', expected), 'Invalid digest'
archive = ROOT / 'publicacao' / f'ESTUDIO_KIARA_V{seq}.zip'
assert archive.is_file(), 'Missing archive'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected, 'Archive SHA-256 mismatch'
sys.path.insert(0, str(ROOT / 'ESTUDIO_KIARA'))
from online_updates import verify_archive
verify_archive(archive, seq, expected)
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('ESTUDIO_KIARA/MANIFESTO.json'))
    for name, digest in manifest.items():
        source = ROOT / 'ESTUDIO_KIARA' / name
        assert source.is_file(), f'Missing source: {name}'
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest, f'Source mismatch: {name}'
        assert source.suffix in ('.py', '.js', '.css', '.html', '.bat') or name in ('VERSAO.json', 'requirements.txt', 'requirements-voz.txt'), f'Non-program file: {name}'
print(f'Verified kiara-v{seq}: {len(manifest)} program files')
