"""Update an existing portable Kiara folder from this extracted candidate.

The existing installer stages program files, preserves local settings/media,
and keeps backups. This helper only chooses and validates the old folder.
"""

from __future__ import annotations

import json
from pathlib import Path

from instalar_kiara import install_package
from kiara3.release import PRODUCT


def validate_old_folder(source: Path, selected: Path) -> Path:
    source = Path(source).resolve()
    selected = Path(selected).resolve()
    if selected.name.lower() != "iniciar_kiara_3.bat" or not selected.is_file():
        raise RuntimeError("Selecione INICIAR_KIARA_3.bat da pasta Kiara em uso.")
    old = selected.parent
    try:
        current = json.loads((old / "VERSAO3.json").read_text(encoding="utf-8"))
        candidate = json.loads((source / "VERSAO3.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("A pasta selecionada não contém uma versão válida da Kiara.") from exc
    if (current.get("product") != PRODUCT or candidate.get("product") != PRODUCT or
            type(current.get("sequence")) is not int or type(candidate.get("sequence")) is not int or
            current["sequence"] >= candidate["sequence"]):
        raise RuntimeError("Selecione a pasta da versão anterior da Kiara.")
    if old == source or old.is_relative_to(source) or source.is_relative_to(old):
        raise RuntimeError("Extraia a versão nova fora da pasta antiga e tente novamente.")
    return old


def choose_old_launcher() -> Path:
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            selected = filedialog.askopenfilename(
                parent=root, title="Escolha INICIAR_KIARA_3.bat na pasta antiga",
                filetypes=[("Inicializador da Kiara", "INICIAR_KIARA_3.bat"), ("Todos os arquivos", "*.*")],
            )
        finally:
            root.destroy()
        return Path(selected) if selected else Path()
    except (ImportError, OSError, RuntimeError):
        value = input("Cole o caminho de INICIAR_KIARA_3.bat da pasta antiga: ").strip().strip('"')
        return Path(value) if value else Path()


def main() -> int:
    source = Path(__file__).resolve().parent
    selected = choose_old_launcher()
    if selected == Path():
        print("Atualização cancelada. A pasta antiga foi preservada.")
        return 1
    try:
        old = validate_old_folder(source, selected)
        print("Atualizando a pasta: " + str(old))
        install_package(source, old, shortcuts=False)
    except (OSError, RuntimeError, ValueError) as exc:
        print("Atualização não realizada: " + str(exc))
        return 1
    print("Atualização concluída. Abra INICIAR_KIARA_3.bat na mesma pasta de antes.")
    print("Configurações e dados foram preservados; os arquivos antigos do programa ficaram em backups-programa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
