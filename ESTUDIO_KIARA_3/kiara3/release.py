"""Monta o pacote público de atualização (somente programa; sem dados nem imagens)."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

PRODUCT = "estudio-kiara-3"
TOP = "ESTUDIO_KIARA_3"
SKIP_DIRS = {"dados", "__pycache__", ".git", "assets", "publicacao3", "PARA_O_GITHUB"}
SKIP_SUFFIX = {".zip", ".pyc", ".sqlite3", ".db", ".wal", ".shm"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def program_files(root: Path):
    root = Path(root)
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or set(rel.parts) & SKIP_DIRS or path.suffix.lower() in SKIP_SUFFIX:
            continue
        if len(rel.parts) == 1:
            allowed = rel.suffix.lower() in {".py", ".bat", ".sh"} or rel.name in {
                "VERSAO3.json", "config.json", "requirements-obs.txt", "requirements-capture.txt", "requirements-core.txt"}
        elif rel.as_posix() in {"kiara3/static/media/encerramento.webm", "kiara3/static/media/encerramento.mp4", "kiara3/static/media/bingo.wav"}:
            allowed = True
        elif rel.parts[0] == "kiara3":
            allowed = rel.suffix.lower() in {".py", ".html", ".js", ".css"}
        elif rel.parts[0] == "ferramentas":
            allowed = rel.suffix.lower() == ".py"
        else:
            allowed = False
        if allowed:
            yield rel


def build(root: Path, out_dir: Path) -> tuple[Path, dict]:
    """Gera ESTUDIO_KIARA_3_V{N}.zip e LATEST3.json em out_dir."""
    root, out_dir = Path(root), Path(out_dir)
    info = json.loads((root / "VERSAO3.json").read_text(encoding="utf-8"))
    seq = info["sequence"]
    if info.get("product") != PRODUCT or type(seq) is not int or seq < 1:
        raise ValueError("VERSAO3.json inválido")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"ESTUDIO_KIARA_3_V{seq}.zip"
    if target.exists():
        raise FileExistsError(f"{target.name} já existe: aumente 'sequence' em VERSAO3.json para uma nova versão")
    manifest = {rel.as_posix(): sha256((root / rel).read_bytes()) for rel in program_files(root)}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for name in manifest:
            z.write(root / name, f"{TOP}/{name}")
        z.writestr(f"{TOP}/MANIFESTO3.json", json.dumps(manifest, indent=1, sort_keys=True))
    meta = {"product": PRODUCT, "sequence": seq, "version": info.get("version", ""),
            "sha256": sha256(target.read_bytes())}
    (out_dir / "LATEST3.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    return target, meta
