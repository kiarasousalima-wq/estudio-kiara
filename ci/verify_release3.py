"""Check the public V4 archive against the committed program source."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
meta = json.loads((root / "publicacao3/LATEST3.json").read_text())
assert meta["product"] == "estudio-kiara-3"
assert meta["sequence"] == 4 and meta["version"] == "4.0.2"
assert re.fullmatch(r"[0-9a-f]{64}", meta["sha256"])
archive = root / "publicacao3/ESTUDIO_KIARA_3_V4.zip"
assert hashlib.sha256(archive.read_bytes()).hexdigest() == meta["sha256"]
with zipfile.ZipFile(archive) as z:
    top = "ESTUDIO_KIARA_3/"
    manifest = json.loads(z.read(top + "MANIFESTO3.json"))
    names = {item.filename[len(top):] for item in z.infolist() if not item.is_dir()}
    assert names == set(manifest) | {"MANIFESTO3.json"}
    assert json.loads(z.read(top + "VERSAO3.json"))["version"] == "4.0.2"
    for name, digest in manifest.items():
        assert not name.startswith(("dados/", "tests/", "kiara3/static/assets/"))
        assert "/../" not in name and not name.startswith("/")
        content = z.read(top + name)
        assert hashlib.sha256(content).hexdigest() == digest
        assert (root / "ESTUDIO_KIARA_3" / name).read_bytes() == content
print(f"Pacote público V4 verificado: {len(manifest)} arquivos, SHA-256 {meta['sha256']}")
