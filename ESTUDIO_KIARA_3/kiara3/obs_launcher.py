"""Open the installed OBS Studio GUI on this Windows desktop, without starting a stream.

Only the already authenticated Mobile command may call this. No request supplies
an executable path or command-line arguments.
"""

import csv
import os
from pathlib import Path
import shutil
import subprocess
import time


def _running():
    tasklist = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tasklist.exe"
    result = subprocess.run([str(tasklist), "/FI", "IMAGENAME eq obs64.exe", "/FO", "CSV", "/NH"],
                            capture_output=True, text=True, timeout=5, check=True)
    return any(row and row[0].strip().casefold() == "obs64.exe"
               for row in csv.reader(result.stdout.splitlines()))


def _candidates():
    for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(key):
            yield Path(os.environ[key]) / "obs-studio" / "bin" / "64bit" / "obs64.exe"
    try:
        import winreg
        path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\obs64.exe"
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, path) as key:
                    yield Path(winreg.QueryValueEx(key, None)[0])
            except OSError:
                continue
    except ImportError:
        pass
    found = shutil.which("obs64.exe")
    if found:
        yield Path(found)


def _locate():
    for path in _candidates():
        # Launch only the OBS binary from its expected installation layout.
        if (path.name.casefold() == "obs64.exe" and path.parent.name.casefold() == "64bit"
                and path.parent.parent.name.casefold() == "bin"
                and path.parent.parent.parent.name.casefold() == "obs-studio" and path.is_file()):
            return path
    return None


def open_obs(system=None):
    """Return iniciado, ja_aberto, nao_encontrado, or falha; never stream."""
    if (system or os.name) != "nt":
        return "falha"
    try:
        if _running():
            return "ja_aberto"
        exe = _locate()
        if exe is None:
            return "nao_encontrado"
        subprocess.Popen([str(exe)], cwd=str(exe.parent), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        time.sleep(1.5)
        return "iniciado" if _running() else "falha"
    except (OSError, subprocess.SubprocessError):
        return "falha"
