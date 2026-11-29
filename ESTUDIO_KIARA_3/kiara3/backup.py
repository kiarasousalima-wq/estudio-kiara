"""Cópia de segurança consistente do banco SQLite, com rotação."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .core import TZ

PREFIX = "kiara-"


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
