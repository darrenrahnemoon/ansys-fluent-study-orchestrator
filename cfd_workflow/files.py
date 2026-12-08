"""File operations shared by stages that read inputs and publish artifacts."""

import hashlib
import json
from pathlib import Path


def file_digest(path: Path) -> str:
    """Hash the exact bytes handed off to a vendor without loading a large CAD file."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_file(path: Path) -> None:
    """Catch a vendor export that returned without writing usable output."""
    if not path.is_file() or not path.stat().st_size:
        raise RuntimeError(f"The vendor did not produce {path.name}.")


def write_json(path: Path, value: object) -> None:
    # The previous valid manifest survives an interrupted write.
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)
