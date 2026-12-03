"""Diagnóstico de instalação: verifica o computador antes de transmitir."""

from __future__ import annotations

from contextlib import closing
import socket
import sqlite3
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from kiara3 import __version__  # noqa: E402
from kiara3.core import ANIMAL_IMAGES  # noqa: E402

URLS = {
    "Bicho Certo": "https://bichocerto.com/resultados/rj/para-todos/",
    "Bicho Loterias": "https://bicholoterias.com.br/resultado-deu-no-poste/",
    "Caixa (Federal)": "https://servicebus2.caixa.gov.br/portaldeloterias/api/federal",
}


def port_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def port_open(port):
    with socket.socket() as s:
        s.settimeout(1.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def check_python():
    ok = sys.version_info >= (3, 11)
    return ("OK" if ok else "FALHA", f"Python {sys.version.split()[0]}" + ("" if ok else " (precisa 3.11 ou superior)"))


def check_files():
    missing = [n for n in ANIMAL_IMAGES + ("kiara_espera",) if not (ROOT / "kiara3/static/assets" / f"{n}.png").exists()]
    return ("OK", "Imagens da Kiara e dos 25 animais presentes") if not missing else ("FALHA", "Faltam imagens: " + ", ".join(missing))


def check_data(data_dir):
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        probe = data_dir / ".teste"
        probe.write_text("ok")
        probe.unlink()
    except OSError as exc:
        return ("FALHA", f"Sem permissão para gravar em {data_dir}: {exc}")
    db = data_dir / "kiara.sqlite3"
    if db.exists():
        try:
            with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
                res = con.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.Error as exc:
            return ("FALHA", f"Banco ilegível: {exc}")
        return ("OK", "Banco íntegro") if res == "ok" else ("FALHA", f"Banco com erro: {res}")
    return ("OK", "Pasta de dados gravável (banco será criado na primeira execução)")


def check_url(name, url):
    try:
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
            return ("OK", f"{name} acessível (HTTP {r.status})")
    except Exception as exc:  # rede varia muito; qualquer falha vira aviso
        return ("AVISO", f"{name} não respondeu: {str(exc)[:80]}")


def check_ranking(game):
    """Testa o leitor real do TOP 5 (a mesma rotina que a transmissão usa)."""
    from kiara3.stats import fetch_ranking
    try:
        items = fetch_ranking(game)["items"]
        top = ", ".join(f"{i['name']} ({i['days']}d)" for i in items[:3])
        return ("OK", f"TOP 5 de {game} lido: {top}...")
    except Exception as exc:
        return ("AVISO", f"Leitor do TOP 5 de {game} falhou: {str(exc)[:90]} (a tela esconde o ranking externo)")


def check_obs_library():
    # Same import used by OBS._connect, not the obsolete obsws-python package.
    try:
        from websockets.sync.client import connect  # noqa: F401
    except ImportError:
        return ("AVISO", "websockets ausente ou incompatível; use requirements-obs.txt")
    return ("OK", "websockets: cliente OBS disponível")


def run(data_dir=None, port=8790, network=True):
    data_dir = Path(data_dir or ROOT / "dados")
    rows = [("Versão", ("OK", f"Estúdio Kiara {__version__}")), ("Python", check_python()),
            ("Arquivos", check_files()), ("Dados", check_data(data_dir))]
    rows.append(("Porta", ("OK", f"Porta {port} livre") if port_free(port) else
                 ("AVISO", f"Porta {port} em uso (talvez o estúdio já esteja aberto; senão use --port 8791)")))
    rows.append(("OBS", ("OK", "Porta TCP 4455 respondeu; autenticação OBS ainda não verificada") if port_open(4455) else
                 ("AVISO", "OBS WebSocket não respondeu em 4455 (ignore se OBS está fechado ou se não usa troca de cenas)")))
    rows.append(("Biblioteca OBS", check_obs_library()))
    if network:
        rows += [("Fonte", check_url(n, u)) for n, u in URLS.items()]
        rows += [("TOP 5", check_ranking(g)) for g in ("rio", "look", "federal")]
    return rows


def main(argv=None):
    rows = run(network="--sem-rede" not in (argv or sys.argv[1:]))
    lines = [f"[{status:<5}] {name}: {msg}" for name, (status, msg) in rows]
    report = "\n".join(lines)
    print(report)
    fails = sum(1 for _, (s, _) in rows if s == "FALHA")
    print(f"\n{'PRONTO PARA ENSAIO' if not fails else str(fails) + ' problema(s) a corrigir antes de usar'}")
    try:
        (ROOT / "dados").mkdir(exist_ok=True)
        (ROOT / "dados" / "diagnostico.txt").write_text(report + "\n", encoding="utf-8")
    except OSError:
        pass
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
