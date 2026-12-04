"""Optional local recognition dependencies. No downloads on application startup."""
from pathlib import Path
import json
import sys
import struct

ROOT = Path(__file__).resolve().parents[1]
READY = "_kiara_voice_ready.json"

def activate(root=ROOT):
    """Use only the separately prepared local package directory, after core."""
    root = Path(root).resolve()
    directory = root / "voz_local" / "deps"
    try:
        if not directory.is_dir() or directory.resolve() != directory:
            return False
        marker = json.loads((directory / READY).read_text(encoding="utf-8"))
        if marker.get("format") != 1 or marker.get("python") != list(sys.version_info[:2]) or marker.get("bits") != struct.calcsize("P") * 8:
            return False
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    path = str(directory)
    if path not in sys.path:
        sys.path.append(path)
    return True
