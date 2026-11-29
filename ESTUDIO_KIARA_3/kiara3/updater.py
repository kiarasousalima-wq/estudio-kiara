"""Atualização online segura: confere SHA-256 e manifesto e instala em pasta separada."""

from __future__ import annotations

import io
import json
import re
import shutil
import socket
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .release import PRODUCT, TOP, sha256

DEFAULT_REPO = "kiarasousalima-wq/estudio-kiara"
ALLOWED_HOSTS = {"raw.githubusercontent.com", "github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com"}
MAX_ZIP = 32 * 1024 * 1024
MAX_UNPACKED = 160 * 1024 * 1024
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}\Z")
HEX_RE = re.compile(r"[0-9a-f]{64}\Z")
KEEP = ("dados", "assets", "kiara3/static/assets", "kiara3/static/media", "config.json", "modelos")


class UpdateError(Exception):
    pass


def validate_repo(repo: str) -> str:
    if not isinstance(repo, str) or not REPO_RE.fullmatch(repo) or ".." in repo:
        raise UpdateError("Informe owner/repo de um repositório GitHub público.")
    return repo


def local_sequence(root: Path) -> int:
    try:
        info = json.loads((Path(root) / "VERSAO3.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UpdateError("VERSAO3.json ausente ou inválido.") from exc
    seq = info.get("sequence") if isinstance(info, dict) else None
    if info.get("product") != PRODUCT or type(seq) is not int or seq < 1:
        raise UpdateError("Identificação de versão incompatível.")
    return seq


def _get(url: str, opener, limit: int) -> bytes:
    request = Request(url, headers={"User-Agent": "EstudioKiara3-Updater"})
    with opener(request, timeout=20) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname not in ALLOWED_HOSTS:
            raise UpdateError("Endereço inesperado no canal de atualização.")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("Arquivo do canal acima do limite.")
    return data


def latest(repo: str, opener=urlopen) -> dict:
    repo = validate_repo(repo)
    raw = _get(f"https://raw.githubusercontent.com/{repo}/main/publicacao3/LATEST3.json", opener, 4096)
    try:
        meta = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise UpdateError("LATEST3.json inválido.") from exc
    seq = meta.get("sequence") if isinstance(meta, dict) else None
    if meta.get("product") != PRODUCT or type(seq) is not int or seq < 1 or not HEX_RE.fullmatch(str(meta.get("sha256", ""))):
        raise UpdateError("LATEST3.json fora do padrão.")
    return meta


def check(root: Path, repo: str = DEFAULT_REPO, opener=urlopen) -> dict:
    current = local_sequence(root)
    meta = latest(repo, opener)
    return {"current": current, "latest": meta["sequence"], "version": meta.get("version", ""),
            "available": meta["sequence"] > current}


def verify_archive(data: bytes, seq: int, digest: str) -> dict:
    """Confere o ZIP inteiro antes de extrair; devolve o manifesto."""
    if sha256(data) != digest:
        raise UpdateError("SHA-256 do pacote não confere. Nada foi instalado.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UpdateError("Pacote corrompido.") from exc
    total = 0
    for info in z.infolist():
        p = PurePosixPath(info.filename)
        if p.is_absolute() or ".." in p.parts or not p.parts or p.parts[0] != TOP or (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise UpdateError("Pacote com caminho inválido.")
        total += info.file_size
    if total > MAX_UNPACKED:
        raise UpdateError("Pacote descompactado acima do limite.")
    try:
        manifest = json.loads(z.read(f"{TOP}/MANIFESTO3.json"))
        version = json.loads(z.read(f"{TOP}/VERSAO3.json"))
    except (KeyError, ValueError) as exc:
        raise UpdateError("Manifesto ausente ou inválido.") from exc
    if version.get("sequence") != seq or version.get("product") != PRODUCT:
        raise UpdateError("Versão interna diferente da anunciada.")
    names = {i.filename[len(TOP) + 1:] for i in z.infolist() if not i.is_dir()} - {"MANIFESTO3.json"}
    if names != set(manifest):
        raise UpdateError("Arquivos do pacote não batem com o manifesto.")
    for name, expected in manifest.items():
        if sha256(z.read(f"{TOP}/{name}")) != expected:
            raise UpdateError(f"Arquivo alterado no pacote: {name}")
    if "kiara3/__init__.py" not in manifest:
        raise UpdateError("Pacote sem o programa principal.")
    return manifest


def install(root: Path, repo: str = DEFAULT_REPO, opener=urlopen, running=None) -> Path:
    """Instala a versão nova ao lado da atual. Não apaga nem altera a instalação em uso."""
    root = Path(root).resolve()
    if running and running():
        raise UpdateError("Feche o estúdio (janela preta) antes de atualizar.")
    meta = latest(repo, opener)
    seq = meta["sequence"]
    if seq <= local_sequence(root):
        raise UpdateError("Você já está na versão mais recente.")
    target = root.parent / f"ESTUDIO_KIARA_3_V{seq}"
    if target.exists():
        raise UpdateError(f"A pasta {target.name} já existe; renomeie ou apague antes.")
    data = _get(f"https://github.com/{validate_repo(repo)}/releases/download/kiara3-v{seq}/ESTUDIO_KIARA_3_V{seq}.zip", opener, MAX_ZIP)
    manifest = verify_archive(data, seq, meta["sha256"])
    tmp = Path(tempfile.mkdtemp(prefix=".kiara-update-", dir=root.parent))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for name in manifest:
                out = tmp / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(f"{TOP}/{name}"))
            (tmp / "MANIFESTO3.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        for rel in KEEP:
            src = root / rel
            if src.is_dir():
                # Preferir a mídia privada existente; os defaults novos que
                # ainda não existem na origem permanecem no pacote extraído.
                shutil.copytree(src, tmp / rel, dirs_exist_ok=True)
            elif src.is_file():
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, tmp / rel)
        tmp.replace(target)
        if (root.parent / "current_program.txt").is_file():
            from instalar_kiara import promote_install
            try:
                promote_install(target, home=root.parent)
            except BaseException:
                shutil.rmtree(target, ignore_errors=True)
                raise
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return target


def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    root = Path(__file__).resolve().parent.parent
    repo = DEFAULT_REPO
    try:
        info = check(root, repo)
        print(f"Versão instalada: {info['current']} · Mais recente no canal: {info['latest']} {info['version']}")
        if not info["available"]:
            print("Você já está na versão mais recente.")
            return 0
        if "--instalar" not in args:
            print("Há uma versão nova. Execute ATUALIZAR_KIARA_3.bat e confirme para instalar.")
            return 0
        new = install(root, repo, running=lambda: _port_open(8790))
        print(f"Instalada em: {new}\nAbra o INICIAR_KIARA_3.bat DESSA pasta. A versão antiga continua intacta, para voltar se precisar.")
        return 0
    except UpdateError as exc:
        print(f"Atualização não realizada: {exc}")
        return 1
    except Exception as exc:
        print(f"Não foi possível consultar o canal: {str(exc)[:120]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
