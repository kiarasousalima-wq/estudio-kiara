"""Cópia de segurança do SQLite, com rotação e restauração isolada."""

from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .core import TZ

PREFIX = "kiara-"
PROFILE_DATABASE = "kiara.sqlite3"
CORE_COLUMNS = {
    "events": {"id", "game", "draw_at", "label", "created_at", "confirmed_at"},
    "observations": {"event_id", "source_id", "method", "prizes", "observed_at"},
    "settings": {"key", "value"},
    "audit": {"id", "at", "action", "detail"},
}


def make_backup(store, dest_dir: Path, keep: int = 14, now: datetime | None = None) -> Path:
    """Copia o banco ativo (sem fechá-lo) e mantém só as `keep` cópias mais recentes."""
    if keep < 1:
        raise ValueError("keep deve ser pelo menos 1")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(TZ)).strftime("%Y%m%d-%H%M%S")
    while True:
        target = dest_dir / f"{PREFIX}{stamp}-{uuid4().hex}.sqlite3"
        temp = target.with_suffix(".tmp")
        try:
            # Keep reservations outside the finalized snapshots, including after a crash.
            with temp.open("xb"):
                pass
        except FileExistsError:
            continue
        # Check after acquiring the reservation: another copy may have just finished.
        if target.exists() or target.is_symlink():
            temp.unlink()
            continue
        break
    try:
        out = sqlite3.connect(temp)
        try:
            with store.lock:
                store.db.backup(out)
            ok = out.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            out.close()
        if ok != "ok":
            raise RuntimeError(f"Cópia recusada: verificação de integridade retornou {ok}")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"O destino do backup já existe: {target.name}")
        temp.replace(target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    # UUIDs have no chronological order. Always keep this completed snapshot,
    # then retain the newest previous copies, including legacy filenames.
    previous = sorted((p for p in dest_dir.glob(f"{PREFIX}*.sqlite3") if p != target),
                      key=lambda p: p.stat().st_mtime_ns)
    for old in previous[:max(0, len(previous) - keep + 1)]:
        old.unlink(missing_ok=True)
    return target


def restore_backup(source: Path, data_dir: Path) -> Path:
    """Restaura um backup em um diretório novo, com a saída em emergência."""
    source = Path(source).resolve(strict=True)
    data_dir = Path(data_dir)
    if not source.is_file():
        raise ValueError("Escolha um arquivo de backup SQLite.")
    if data_dir.exists() or data_dir.is_symlink():
        raise FileExistsError(f"O destino já existe: {data_dir}")

    # Prepare and validate the profile before making it available to the server.
    with TemporaryDirectory(prefix=".kiara-restauracao-", dir=data_dir.parent) as work:
        staged = Path(work) / PROFILE_DATABASE
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original, \
                closing(sqlite3.connect(staged)) as copy:
            original.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("O backup não passou na verificação de integridade.")
            tables = {name for name, in copy.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'")}
            for table, required in CORE_COLUMNS.items():
                columns = {name for name, in copy.execute(
                    "SELECT name FROM pragma_table_info(?)", (table,))}
                if table not in tables or not required.issubset(columns):
                    raise ValueError("O backup não pertence ao Palpites Hoje da Kiara 4.x.")
            if copy.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("O backup tem referências internas inválidas.")
            copy.execute("PRAGMA journal_mode=DELETE")
            with copy:
                copy.executemany(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (("publishing", "false"), ("hold", "true")),
                )
        data_dir.mkdir()
        try:
            return staged.replace(data_dir / PROFILE_DATABASE)
        except OSError:
            # Remove only our empty reservation. Preserve any concurrent changes.
            try:
                data_dir.rmdir()
            except OSError:
                pass
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Restaurar um backup em um perfil novo da Kiara.")
    parser.add_argument("backup", type=Path)
    parser.add_argument("perfil_novo", type=Path)
    args = parser.parse_args(argv)
    try:
        database = restore_backup(args.backup, args.perfil_novo)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Restauração recusada. {exc}\n")
    print(f"Banco restaurado em {database}. Publicação desativada e saída em emergência.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
