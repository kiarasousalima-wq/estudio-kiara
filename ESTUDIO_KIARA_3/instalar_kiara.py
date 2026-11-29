"""Instalação local Windows, sem dependências além da biblioteca padrão.

Recebe uma pasta extraída. O código vem da allowlist pública; dados e mídia
são mesclados somente quando ainda não existem na instalação de destino.
"""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

from kiara3.release import program_files

PRESERVE_TREES = ("dados", "assets", "modelos", "kiara3/static/assets", "kiara3/static/media")
REQUIRED = ("PREPARAR_AMBIENTE.py", "EXECUTAR_KIARA.bat", "INICIAR_KIARA_3.bat",
            "ATUALIZAR_KIARA_3.bat", "kiara3/__init__.py", "VERSAO3.json")


def install_dir():
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("LOCALAPPDATA ausente. Execute INSTALAR_KIARA.bat no Windows.")
    return Path(local) / "PalpitesHojeDaKiara" / "programa"


def studio_running():
    # Mesmo bloqueio conservador usado pelo atualizador: nunca trocar código
    # enquanto o servidor padrão estiver aberto, inclusive durante uma live.
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex(("127.0.0.1", 8790)) == 0


def _literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def shortcut_script(root):
    """PowerShell literal; Desktop é resolvido pelo Windows, inclusive OneDrive."""
    root = Path(root).resolve()
    home = root.parent
    lines = ["$ErrorActionPreference = 'Stop'",
             "$desktop = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)",
             "if (-not $desktop) { throw 'Windows nao informou a Area de Trabalho.' }",
             "$shell = New-Object -ComObject WScript.Shell",
             "$cmd = Join-Path ([Environment]::SystemDirectory) 'cmd.exe'"]
    for label, batch in (("Palpites Hoje da Kiara", "ABRIR_KIARA.bat"),
                         ("Procurar atualizacoes da Kiara", "PROCURAR_ATUALIZACOES.bat")):
        arguments = '/d /v:off /s /c ""' + str(home / batch) + '""'
        lines += ["$link = $shell.CreateShortcut((Join-Path $desktop " + _literal(label + ".lnk") + "))",
                  "$link.TargetPath = $cmd", "$link.Arguments = " + _literal(arguments),
                  "$link.WorkingDirectory = " + _literal(home), "$link.Save()"]
    return "\n".join(lines)


def create_shortcuts(root):
    if os.name != "nt":
        raise RuntimeError("A criação dos atalhos requer Windows.")
    script = base64.b64encode(shortcut_script(root).encode("utf-16-le")).decode("ascii")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", script],
                   check=True, capture_output=True, text=True)


def _write_atomic(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".kiara-pointer-", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def promote_install(path, home=None):
    """Aponta os atalhos estáveis para uma instalação já pronta.

    O atualizador chama esta função somente depois de validar e instalar a nova
    versão. Em falha, ponteiro e launchers voltam aos conteúdos anteriores.
    """
    path = Path(path).resolve()
    home = Path(home).resolve() if home is not None else path.parent
    for relative in REQUIRED:
        if not (path / relative).is_file():
            raise RuntimeError("Não é possível ativar pacote incompleto: " + relative)
    if any(character in str(path) for character in "\r\n"):
        raise RuntimeError("Caminho de instalação inválido.")
    home.mkdir(parents=True, exist_ok=True)
    content = {"current_program.txt": (str(path) + "\n").encode("utf-8")}
    for launcher, batch in (("ABRIR_KIARA.bat", "INICIAR_KIARA_3.bat"),
                            ("PROCURAR_ATUALIZACOES.bat", "ATUALIZAR_KIARA_3.bat")):
        # Sem CALL: evita uma segunda expansão de %, &, etc. no caminho lido.
        script = ('@echo off\r\nsetlocal DisableDelayedExpansion\r\nchcp 65001 >nul\r\n'
                  'set "KIARA_PROGRAM="\r\n'
                  'set /p "KIARA_PROGRAM="<"%~dp0current_program.txt"\r\n'
                  'if not defined KIARA_PROGRAM goto ausente\r\n'
                  'if not exist "%KIARA_PROGRAM%\\' + batch + '" goto ausente\r\n'
                  'cd /d "%KIARA_PROGRAM%"\r\n'
                  '"%KIARA_PROGRAM%\\' + batch + '"\r\n'
                  'exit /b %ERRORLEVEL%\r\n:ausente\r\n'
                  'echo Instalacao nao localizada. Execute INSTALAR_KIARA.bat novamente.\r\npause\r\nexit /b 1\r\n')
        content[launcher] = script.encode("ascii")
    before = {name: (home / name).read_bytes() if (home / name).exists() else None for name in content}
    changed = []
    try:
        # O ponteiro é publicado por último, depois dos dois launchers.
        for name in (*[name for name in content if name != "current_program.txt"], "current_program.txt"):
            _write_atomic(home / name, content[name])
            changed.append(name)
    except BaseException:
        for name in reversed(changed):
            if before[name] is None:
                (home / name).unlink(missing_ok=True)
            else:
                _write_atomic(home / name, before[name])
        raise
    return path


def _safe_file(root, relative):
    path = root / relative
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != root.parent):
        raise RuntimeError("Instalação não aceita links simbólicos: " + str(path))
    if not path.resolve().is_relative_to(root.resolve()):
        raise RuntimeError("Arquivo fora da pasta de instalação: " + str(path))
    return path


def install_package(source, destination=None, *, shortcuts=True, running=studio_running):
    """Copia o pacote e retorna destino; nunca apaga dados ou arquivos extras.

    Arquivos antigos substituídos ficam em backups-programa, ao lado de programa.
    Se a cópia ou ativação falhar, restaura os arquivos alterados antes do erro.
    A atualização online continua sendo uma ação manual do atalho separado.
    """
    source = Path(source).resolve()
    destination = Path(destination if destination is not None else install_dir()).resolve()
    for relative in REQUIRED:
        if not _safe_file(source, relative).is_file():
            raise RuntimeError("Pacote incompleto: falta " + relative)
    if running():
        raise RuntimeError("Feche o estúdio (janela preta) antes de instalar ou atualizar os atalhos.")
    if source == destination:
        promote_install(destination)
        if shortcuts:
            create_shortcuts(destination)
        return destination
    if source.is_relative_to(destination) or destination.is_relative_to(source):
        raise RuntimeError("As pastas de origem e destino não podem estar uma dentro da outra.")

    # Nunca sobrescrever preferências, artes particulares, modelos ou mídia.
    # MANIFESTO3 descreve o pacote público original, não a instalação mesclada
    # com config/mídia privados; a allowlist não copia esse manifesto para cá.
    files = {relative for relative in program_files(source)
             if relative.as_posix() != "config.json" and
             not any(relative.is_relative_to(tree) for tree in PRESERVE_TREES)}
    if (source / "config.json").is_file() and not (destination / "config.json").exists():
        files.add(Path("config.json"))
    for tree in PRESERVE_TREES:
        directory = source / tree
        if directory.is_dir():
            for path in directory.rglob("*"):
                relative = path.relative_to(source)
                if path.is_file() and not (destination / relative).exists():
                    files.add(relative)

    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = destination.parent / "backups-programa" / (str(time.time_ns()))
    written, originals = [], []
    # Complete staging before changing any installed file.
    with tempfile.TemporaryDirectory(prefix=".kiara-install-", dir=destination.parent) as temporary:
        staging = Path(temporary)
        for relative in sorted(files):
            src, target = _safe_file(source, relative), _safe_file(destination, relative)
            if target.exists() and not target.is_file():
                raise RuntimeError("Destino não é um arquivo: " + str(target))
            staged = staging / relative
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, staged)
        try:
            for relative in sorted(files):
                target = destination / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    old = backup / relative
                    old.parent.mkdir(parents=True, exist_ok=True)
                    target.replace(old)
                    originals.append(relative)
                (staging / relative).replace(target)
                written.append(relative)
            # A ativação também faz parte da transação: promote_install repõe
            # ponteiro/launchers e este bloco repõe o código se ela falhar.
            promote_install(destination)
        except BaseException:
            for relative in reversed(written):
                (destination / relative).unlink(missing_ok=True)
            for relative in reversed(originals):
                (backup / relative).replace(destination / relative)
            raise
    if shortcuts:
        # O programa já está instalado se a política do Windows impedir atalhos;
        # repetir o instalador recria-os sem perder os dados existentes.
        create_shortcuts(destination)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description="Instala o pacote extraído da Kiara sem apagar dados.")
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args(argv)
    try:
        target = install_package(args.source, args.destination)
        print("Kiara instalada em: " + str(target))
        print("Use os atalhos da Área de Trabalho. As atualizações são consultadas somente quando você pedir.")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print("Instalação interrompida: " + str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
