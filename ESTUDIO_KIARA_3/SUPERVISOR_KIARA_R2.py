"""R2 supervisor: only monitors its own child, never an old server."""
import os
import argparse
import webbrowser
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
    parser=argparse.ArgumentParser()
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--obs-auto-only",action="store_true")
    args=parser.parse_args()
    if (ROOT/"PACOTE_ISOLADO_R2.json").is_file():
        from kiara3.build_identity import verify_package
        try:
            verify_package(ROOT)
        except (OSError,ValueError) as exc:
            print(str(exc),flush=True)
            return 1
    logdir=ROOT/"logs"
    logdir.mkdir(exist_ok=True)
    def log(message):
        line=f"{datetime.now().astimezone().isoformat(timespec='seconds')} {RELEASE}: {message}"
        print(line,flush=True)
        with (logdir/"supervisor_R2.log").open("a",encoding="utf-8") as f:
            f.write(line+"\n")
    for attempt in range(4):
        try:
            guard=bind_guard(PORT,recovery=True)
            guard.close()
        except RuntimeError as exc:
            log(str(exc))
            return 1
        run=secrets.token_hex(16)
        ident=expected(ROOT,run)
        env={k:v for k,v in os.environ.items() if k not in {"PYTHONPATH","PYTHONHOME","KIARA_OBS_PASSWORD","KIARA_WHISPER_MODEL"}}
        env.update(KIARA_R2_RUN_ID=run,PYTHONNOUSERSITE="1")
        child=subprocess.Popen([sys.executable,"-E","-s","-m","kiara3.server","--isolated-r2","--port",str(PORT),"--data",str(ROOT/"dados")]+(["--offline"] if args.offline else [])+(["--obs-auto-only"] if args.obs_auto_only else []),cwd=ROOT,env=env)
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
                        log("Identidade R2 e instalação confirmadas.")
                        if not args.no_browser:
                            try: webbrowser.open(f"http://127.0.0.1:{PORT}/painel",new=2)
                            except Exception: pass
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
