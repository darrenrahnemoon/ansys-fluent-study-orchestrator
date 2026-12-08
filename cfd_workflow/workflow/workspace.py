"""Preserve the study inputs and coordinate access to each run directory."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypedDict

from ..files import file_digest, write_json
from ..fluent.hooks import ZoneNames
from ..spec import Study
from ..spec.python_config import DEFINITION_FOLDER, RESOLVED_NAME


class ProjectState(TypedDict):
    """Receipt for a successful build, persisted as project.json."""

    project: str
    system: str
    linked_cad: str
    zones: ZoneNames
    refinement: str


def snapshot_sources(study: Study, folder: Path) -> Path | None:
    """Copy the exact planned input files and return the archived hook entry."""
    source = folder / "source"
    entry = source / study.hook_snapshot if study.hook_snapshot is not None else None
    receipt = source / "hashes.json"
    # Some runs predate hashes.json. Detect a config format mismatch before
    # copying bytes into an older source directory with a different inventory.
    for filename in (RESOLVED_NAME, "study.yaml", "study.toml"):
        if filename not in study.source_hashes and (source / filename).exists():
            raise RuntimeError(f"Pass the archived {source / filename} to --study for this run.")
    if receipt.exists() and json.loads(receipt.read_text(encoding="utf-8")) != study.source_hashes:
        raise RuntimeError(f"The source inventory does not match the study plan: {source}")
    # An older helper might still be present after a file is removed. Check
    # both Python directories so imports and provenance match the inventory.
    package_roots = [source / DEFINITION_FOLDER]
    if entry is not None and entry.name == "__init__.py":
        package_roots.append(entry.parent)
    archived = {
        path.relative_to(source).as_posix() for root in package_roots for path in root.rglob("*.py")
    }
    if archived - study.sources.keys():
        raise RuntimeError(f"The source snapshot contains unplanned Python modules: {source}")
    for name, digest in study.source_hashes.items():
        destination = source / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        pending = destination.with_suffix(".copying")
        if destination.exists():
            snapshot = destination
        else:
            # Temporary paths keep the canonical snapshot untouched until its
            # hash matches the planned input. Never replace an existing
            # snapshot with the latest CAD or hook just to make resume succeed.
            if name in study.generated_sources:
                pending.write_bytes(study.generated_sources[name])
            else:
                shutil.copyfile(study.sources[name], pending)
            snapshot = pending
        if file_digest(snapshot) != digest:
            raise RuntimeError(f"The source snapshot does not match the study plan: {destination}")
        if snapshot == pending:
            snapshot.replace(destination)
    if not receipt.exists():
        # Publish the file inventory only after a complete snapshot. The
        # next resume can then detect added or removed hook modules as well
        # as edits to existing files, even when using an explicit run root.
        write_json(receipt, study.source_hashes)
    return entry


@contextmanager
def run_lock(folder: Path) -> Iterator[None]:
    """Hold an OS lock while one process changes the project or its manifests."""
    import msvcrt

    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a+b") as handle:
        # A byte-range lock is released when the file handle closes, including
        # when an interrupted process leaves the .lock file on disk.
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError(f"This project directory is already in use: {folder}") from error
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
