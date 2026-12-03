"""V13 supervisor: only monitors its own child, never an old server."""
import os
import secrets
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from kiara3.build_identity import PORT,RELEASE,expected,probe,bind_guard

ROOT=Path(__file__).resolve().parent

def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=4)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()

def main():
    if (ROOT/"PACOTE_ISOLADO_V13.json").is_file():
        from kiara3.core import ANIMAL_IMAGES
        from kiara3.build_identity import verify_package
        try:
            verify_package(ROOT)
            if not (ROOT/"MIGRACAO_V13.json").is_file() or not (ROOT/"dados/kiara.sqlite3").is_file():
                raise ValueError("Execute MIGRAR_DADOS_V13.bat antes de abrir a Kiara.")
            if any(not (ROOT/"kiara3/static/assets"/(name+".png")).is_file() for name in (*ANIMAL_IMAGES,"kiara_espera")):
                raise ValueError("Artes privadas incompletas. Não iniciar uma saída visual incompleta.")
        except (OSError,ValueError) as exc:
            print(str(exc),flush=True)
            return 1
    logdir=ROOT/"logs"
    logdir.mkdir(exist_ok=True)
    def log(message):
        line=f"{datetime.now().astimezone().isoformat(timespec='seconds')} {RELEASE}: {message}"
        print(line,flush=True)
        with (logdir/"supervisor_V13.log").open("a",encoding="utf-8") as f:
            f.write(line+"\n")
    for attempt in range(4):
        try:
            guard=bind_guard(PORT)
            guard.close()
        except RuntimeError as exc:
            log(str(exc))
            return 1
        run=secrets.token_hex(16)
        ident=expected(ROOT,run)
        env={k:v for k,v in os.environ.items() if k not in {"PYTHONPATH","PYTHONHOME","KIARA_OBS_PASSWORD","KIARA_WHISPER_MODEL"}}
        env.update(KIARA_V13_RUN_ID=run,PYTHONNOUSERSITE="1")
        child=subprocess.Popen([sys.executable,"-E","-s","-m","kiara3.server","--isolated-v13","--port",str(PORT),"--data",str(ROOT/"dados")],cwd=ROOT,env=env)
        log(f"Processo próprio iniciado PID {child.pid}; endereço http://127.0.0.1:{PORT}/painel")
        ready=False
        misses=0
        deadline=time.monotonic()+30
        try:
            while child.poll() is None:
                if probe(PORT,ident):
                    misses=0
                    if not ready:
                        ready=True
                        log("Identidade V13 e instalação confirmadas.")
                elif ready:
                    misses+=1
                    if misses>=3:
                        log("Processo próprio perdeu resposta; recuperação limitada.")
                        break
                elif time.monotonic()>deadline:
                    log("Identidade do processo próprio não confirmada.")
                    break
                time.sleep(2)
        except KeyboardInterrupt:
            log("Encerramento solicitado.")
            stop(child)
            return 0
        if child.poll() is None:
            stop(child)
        elif child.returncode==0 and ready:
            return 0
        if not ready:
            log("Inicialização não confirmada. Confira as portas e outras versões.")
            return 1
        if attempt<3:
            time.sleep((2,5,10)[attempt])
    log("Limite de recuperações atingido.")
    return 1

if __name__=="__main__":
    raise SystemExit(main())
