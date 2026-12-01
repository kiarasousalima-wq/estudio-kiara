"""Bootstrap stdlib: seleciona CPython 3.12 x64 padrão para voz e aplicação."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PROBE = "import json,sys,sysconfig,struct,platform;print(json.dumps({'version':list(sys.version_info[:2]),'bits':struct.calcsize('P')*8,'implementation':sys.implementation.name,'machine':platform.machine(),'free_threaded':bool(int(sysconfig.get_config_var('Py_GIL_DISABLED') or 0))}))"


def compatible(info):
    return (info.get('version') == [3, 12] and info.get('bits') == 64 and
            info.get('implementation') == 'cpython' and info.get('machine','').lower() in {'amd64','x86_64'} and info.get('free_threaded') is False)


def inspect(command):
    try:
        result = subprocess.run([*command, '-c', PROBE], capture_output=True, text=True, timeout=20)
        if result.returncode == 0:
            return json.loads(result.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        pass
    return {}


def runtime_dir():
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise RuntimeError('LOCALAPPDATA ausente. Use o inicializador no Windows.')
    return Path(base) / 'PalpitesHojeDaKiara' / 'runtime-py312'


def candidates():
    local = Path(os.environ.get('LOCALAPPDATA', ''))
    return [[str(local / 'Programs/Python/Python312/python.exe')], ['py', '-3.12'],
            [str(Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Python312/python.exe')],
            [sys.executable]]


def choose(commands, probe=inspect):
    for command in commands:
        if compatible(probe(command)):
            return command
    return None


def run(command, log):
    description = 'Executando: ' + ' '.join(str(x) for x in command)
    print(description, flush=True)
    log.write(description + '\n'); log.flush()
    process = subprocess.Popen([str(x) for x in command], cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    with process.stdout:
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line); log.flush()
    code = process.wait()
    if code:
        raise RuntimeError(f'Etapa terminou com código {code}. Veja o log de instalação.')


def binary_install(python, requirements):
    return [str(python), '-m', 'pip', 'install', '--only-binary=:all:', '-r', str(ROOT / requirements)]


def ensure_runtime(log):
    target = runtime_dir()
    python = target / 'Scripts/python.exe'
    if compatible(inspect([str(python)])):
        return python
    base = choose(candidates())
    if base is None:
        winget = shutil.which('winget')
        if not winget:
            raise RuntimeError('Não há CPython 3.12 x64 padrão nem winget. Instale Python 3.12 x64 (python.org) e tente novamente; o Python 3.15t não serve para o motor de voz.')
        try:
            run([winget, 'install', '--id', 'Python.Python.3.12', '--exact', '--architecture', 'x64',
                 '--scope', 'user', '--silent', '--accept-package-agreements', '--accept-source-agreements'], log)
        except RuntimeError:
            if choose(candidates()) is None:
                raise
        base = choose(candidates())
        if base is None:
            raise RuntimeError('Python 3.12 x64 não foi localizado após a instalação. O log contém a resposta do winget.')
    if target.exists():
        backup = target.with_name(target.name + '.incompativel-' + str(time.time_ns()))
        target.rename(backup)
        print('Ambiente incompatível preservado em: ' + str(backup))
    target.parent.mkdir(parents=True, exist_ok=True)
    run([*base, '-m', 'venv', str(target)], log)
    if not compatible(inspect([str(python)])):
        raise RuntimeError('O ambiente criado não é CPython 3.12 x64 padrão; instalação interrompida.')
    return python


def ensure_ocr(log):
    if shutil.which('tesseract') or (Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Tesseract-OCR/tesseract.exe').is_file():
        return
    winget = shutil.which('winget')
    if not winget:
        print('OCR: Tesseract ausente e winget indisponível. A voz pode ser usada; instale Tesseract para OCR.')
        return
    try:
        run([winget, 'install', '--id', 'UB-Mannheim.TesseractOCR', '--exact', '--silent',
             '--accept-package-agreements', '--accept-source-agreements'], log)
    except RuntimeError as exc:
        print('OCR não preparado: ' + str(exc) + ' A voz pode continuar disponível.')


def configure_console():
    # winget emits Unicode progress bars even on a cp1252 Windows console.
    # Preserve native console encoding, replacing only unsupported glyphs.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--capture', action='store_true')
    parser.add_argument('--ocr-only', action='store_true')
    parser.add_argument('--install', action='store_true', help='Instala o programa e cria os atalhos no Windows')
    parser.add_argument('legacy', nargs='?', choices=['voz'])
    args = parser.parse_args(argv)
    logdir = ROOT / 'dados'; logdir.mkdir(exist_ok=True)
    logfile = logdir / ('instalacao_captura.log' if args.capture else 'inicializacao.log')
    with logfile.open('a', encoding='utf-8') as log:
        log.write('\nInício ' + time.strftime('%Y-%m-%d %H:%M:%S') + '\n')
        try:
            if os.name != 'nt':
                raise RuntimeError('Este preparador é para Windows. No Linux use INICIAR_KIARA_3.sh.')
            if args.install:
                from instalar_kiara import studio_running
                if studio_running():
                    raise RuntimeError('Feche o estúdio (janela preta) antes de instalar. O ambiente da live foi preservado.')
            python = ensure_runtime(log)
            print('Ambiente do programa e da captura: ' + str(python))
            log.write('Runtime: ' + str(python) + '\n')
            check = subprocess.run([str(python), '-c', 'import pypdf, websockets, cryptography; assert 14 <= int(websockets.__version__.split(".")[0]) < 17 and cryptography.__version__ == "46.0.4"'], capture_output=True)
            if check.returncode:
                run(binary_install(python, 'requirements-core.txt'), log)
            if args.install:
                from instalar_kiara import install_package
                target = install_package(ROOT)
                print('Kiara instalada em: ' + str(target))
                print('Use os atalhos da Área de Trabalho para abrir o programa e procurar atualizações.')
            elif args.capture:
                run(binary_install(python, 'requirements-capture.txt'), log)
                run([python, '-c', 'from faster_whisper import WhisperModel; import av, onnxruntime; print("Motores de voz carregados.")'], log)
                ensure_ocr(log)
                if not args.ocr_only:
                    run([python, '-m', 'kiara3.capture', '--install-model'], log)
                run([python, '-m', 'kiara3.capture', '--status'], log)
                print('Preparação concluída. Abra o programa e use Palpites e captura para acompanhar o sorteio ao vivo.')
            elif args.run:
                return subprocess.call([str(python), str(ROOT / 'SUPERVISOR_KIARA_3.py')], cwd=ROOT)
            return 0
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            message = 'Preparação interrompida: ' + str(exc)
            print(message); print('Detalhes: ' + str(logfile)); log.write(message + '\n')
            return 1


if __name__ == '__main__':
    raise SystemExit(main())
