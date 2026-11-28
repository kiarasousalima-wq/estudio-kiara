"""Gera o pacote público da versão atual: python ferramentas/gerar_release.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kiara3.release import build  # noqa: E402

try:
    zip_path, meta = build(ROOT, ROOT / "publicacao3")
except FileExistsError as exc:
    sys.exit(f"Nada gerado: {exc}")
print(f"Gerado: {zip_path}\nSHA-256: {meta['sha256']}\nEnvie a pasta 'publicacao3' (zip + LATEST3.json) para o GitHub; veja PARA_O_GITHUB/LEIA_ATUALIZACAO_ONLINE.md")
