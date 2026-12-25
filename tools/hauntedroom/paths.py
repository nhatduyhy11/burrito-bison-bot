"""Writable locations of the desktop app and a safe JSON writer."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
USER_DATA_DIR = Path(
    os.environ.get("HAUNTEDROOM_USER_DATA") or PROJECT_ROOT / "user_data"
)


def write_json_atomic(path: Path, data: object) -> None:
    """Replace ``path`` in one step so that a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=path.name, suffix=".tmp"
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp_name, path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise
