"""Cópia de segurança consistente do banco SQLite, com rotação."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .core import TZ

PREFIX = "kiara-"


def make_backup(store, dest_dir: Path, keep: int = 14, now: datetime | None = None) -> Path:
    """Copia o banco ativo (sem fechá-lo) e mantém só as `keep` cópias mais recentes."""
    if keep < 1:
        raise ValueError("keep deve ser pelo menos 1")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(TZ)).strftime("%Y%m%d-%H%M%S")
    target = dest_dir / f"{PREFIX}{stamp}.sqlite3"
    temp = target.with_suffix(".tmp")
    out = sqlite3.connect(temp)
    try:
        with store.lock:
            store.db.backup(out)
        ok = out.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        out.close()
    if ok != "ok":
        temp.unlink(missing_ok=True)
        raise RuntimeError(f"Cópia recusada: verificação de integridade retornou {ok}")
    temp.replace(target)
    for old in sorted(dest_dir.glob(f"{PREFIX}*.sqlite3"))[:-keep]:
        old.unlink(missing_ok=True)
    return target
