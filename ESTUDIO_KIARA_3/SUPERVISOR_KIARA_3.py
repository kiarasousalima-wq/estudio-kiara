"""Supervisor local: reinício limitado do único processo do Estúdio Kiara."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from kiara3 import __version__


def health(port):
    try:
        with urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as response:
            data = json.load(response)
        return data if data.get("ok") and data.get("version") == __version__ else None
    except (OSError, ValueError, URLError):
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Supervisor do Palpites Hoje da Kiara 4.0")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "dados")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("Porta inválida")
    args.data.mkdir(parents=True, exist_ok=True)
    log_path = args.data / "supervisor.log"

    def log(message):
        line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    if health(args.port):
        log("Estúdio Kiara 3 já responde nesta porta; não foi aberta outra cópia.")
        return 0

    delays = (2, 5, 10)
    for attempt in range(4):
        child = subprocess.Popen([sys.executable, "-m", "kiara3.server", "--port", str(args.port),
                                  "--data", str(args.data)], cwd=Path(__file__).resolve().parent)
        log(f"Servidor iniciado (tentativa {attempt + 1}/4, PID {child.pid}).")
        misses = 0
        forced = False
        try:
            while child.poll() is None:
                time.sleep(3)
                if child.poll() is not None:
                    break
                if health(args.port):
                    misses = 0
                else:
                    misses += 1
                    if misses >= 3:
                        log("Servidor sem resposta em três verificações; encerrando processo para recuperação.")
                        child.terminate()
                        try:
                            child.wait(timeout=4)
                        except subprocess.TimeoutExpired:
                            child.kill()
                            child.wait()
                        forced = True
                        break
        except KeyboardInterrupt:
            log("Encerramento manual solicitado.")
            child.terminate()
            try:
                child.wait(timeout=4)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            return 0
        if child.returncode == 0 and not forced:
            log("Servidor encerrado normalmente.")
            return 0
        log(f"Servidor interrompido (código {child.returncode}).")
        if attempt == 3:
            log("Limite de três recuperações atingido. Verifique o painel, a porta e o registro acima.")
            return 1
        time.sleep(delays[attempt])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
