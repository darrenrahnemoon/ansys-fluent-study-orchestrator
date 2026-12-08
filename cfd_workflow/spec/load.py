"""Read a study and identify every source file needed to reproduce it."""

import hashlib
import json
from pathlib import Path

import yaml

from ..files import file_digest
from ..model.serialization import restore_model
from .definition import ResolvedDefinition
from .object_payload import study_payload
from .plan import Study
from .python_config import (
    CALCULATIONS_NAME,
    DEFINITION_FOLDER,
    RESOLVED,
    RESOLVED_NAME,
    index_meshes,
    resolve_python,
    resolved_files,
)
from .validation import validate_config
from .yaml_input import StudyLoader


def load_study(path: Path, *, allow_legacy_toml: bool = False) -> Study:
    """Plan a study offline. An archived Python plan is loaded without importing its code."""
    path = path.resolve(strict=True)
    resolved: ResolvedDefinition | None = None
    python_sources: dict[Path, bytes] = {}
    generated: dict[str, bytes] = {}
    sources: dict[str, Path] = {}
    source_hashes: dict[str, str] = {}
    archive = path.name == RESOLVED_NAME and path.parent.name == "source"
    if path.suffix.lower() == ".py":
        resolved, python_sources = resolve_python(path)
        generated = resolved_files(resolved)
        raw = resolved["study"]
    elif archive:
        generated = {
            name: (path.parent / name).read_bytes() for name in (RESOLVED_NAME, CALCULATIONS_NAME)
        }
        resolved = RESOLVED.validate_json(generated[RESOLVED_NAME], strict=True)
        raw = resolved["study"]
    else:
        raw, filename, content = read_document(path, allow_legacy_toml)
        sources[filename] = path
        source_hashes[filename] = hashlib.sha256(content).hexdigest()

    data = validate_config(raw, path)
    model = None
    if resolved is not None and resolved["version"] == 2:
        if "objects" not in resolved:
            raise ValueError("A version 2 archive must include its study object graph.")
        model = restore_model(resolved["objects"])
        if validate_config(study_payload(model), path) != data:
            raise ValueError("Resolved study objects do not match the archived vendor settings.")
    project = data["project"]
    hook_setting = project.get("fluent_setup")
    if not hook_setting and model is None:
        raise ValueError("Legacy study definitions require a Fluent setup script.")
    packaged_hook = hook_setting is not None and Path(hook_setting).name == "__init__.py"
    hook_snapshot = None
    if hook_setting is not None:
        hook_snapshot = "fluent_setup/__init__.py" if packaged_hook else "fluent_setup.py"
    legacy_archive = (
        resolved is None
        and path.name in {"study.yaml", "study.toml"}
        and path.parent.name == "source"
        and (path.parent / "input.SLDPRT").is_file()
    )
    archived = archive or legacy_archive
    cad = (path.parent / ("input.SLDPRT" if archived else project["cad"])).resolve(strict=True)
    hook = None
    if hook_setting is not None:
        hook_path = hook_snapshot if archived else hook_setting
        assert hook_path is not None
        hook = (path.parent / hook_path).resolve(strict=True)
        if not hook.is_file():
            raise ValueError("The Fluent setup path must point to a Python file.")
    if not cad.is_file() or cad.suffix.casefold() != ".sldprt":
        raise ValueError("Provide an actual SolidWorks part.")

    sources["input.SLDPRT"] = cad
    source_hashes["input.SLDPRT"] = file_digest(cad)
    if resolved is not None:
        if archive:
            definition_root = path.parent / DEFINITION_FOLDER
            python_sources = {
                child: child.read_bytes() for child in sorted(definition_root.rglob("*.py"))
            }
        else:
            definition_root = path.parent
        # Hook code already has its own canonical archive path. The Python
        # definition inventory holds its entry and any sibling policy modules.
        definition_files = {
            DEFINITION_FOLDER + "/" + child.relative_to(definition_root).as_posix(): child
            for child in python_sources
            if child != hook
            and (hook is None or not packaged_hook or not child.is_relative_to(hook.parent))
        }
        entry = DEFINITION_FOLDER + "/" + resolved["entry"]
        if entry not in definition_files:
            raise ValueError(f"Missing Python definition source {entry}.")
        for name, child in definition_files.items():
            sources[name] = child
            source_hashes[name] = hashlib.sha256(python_sources[child]).hexdigest()
        source_hashes.update(
            {name: hashlib.sha256(content).hexdigest() for name, content in generated.items()}
        )

    # Copy every hook module under one canonical path. Archived hooks can use
    # relative imports from that copy when setting up or collecting a run.
    hook_sources: dict[str, Path] = {}
    if hook is not None and hook_snapshot is not None:
        hook_sources[hook_snapshot] = hook
    if packaged_hook and hook is not None:
        hook_sources = {
            "fluent_setup/" + child.relative_to(hook.parent).as_posix(): child
            for child in sorted(hook.parent.rglob("*.py"))
            if child.is_file()
        }
    for name, child in hook_sources.items():
        hook_bytes = python_sources[child] if child in python_sources else child.read_bytes()
        compile(hook_bytes, str(child), "exec")
        sources[name] = child
        source_hashes[name] = hashlib.sha256(hook_bytes).hexdigest()

    if archive:
        receipt = path.parent / "hashes.json"
        if json.loads(receipt.read_text(encoding="utf-8")) != source_hashes:
            raise ValueError(
                f"The archived study files differ from their recorded hashes: {receipt}"
            )

    # Relative labels give identical sources and numbers the same fingerprint
    # on different machines. A policy result change also changes the run ID.
    digest = hashlib.sha256(json.dumps(source_hashes, sort_keys=True).encode())
    driver = Path(__file__).resolve().parents[1]
    for source in sorted(driver.rglob("*.py")):
        digest.update(source.relative_to(driver).as_posix().encode())
        digest.update(bytes.fromhex(file_digest(source)))
    return Study(
        path=path,
        data=data,
        cad=cad,
        hook=hook,
        fingerprint=digest.hexdigest(),
        sources=sources,
        source_hashes=source_hashes,
        hook_snapshot=hook_snapshot,
        generated_sources=generated,
        calculations=resolved["calculations"] if resolved is not None else {},
        geometry_meshes=index_meshes(resolved) if resolved is not None else {},
        model=model,
    )


def read_document(path: Path, allow_legacy_toml: bool) -> tuple[object, str, bytes]:
    """Read existing declarative studies and keep their original snapshot bytes."""
    source = path.read_bytes()
    content = source.decode("utf-8-sig")
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        try:
            return yaml.load(content, Loader=StudyLoader), "study.yaml", source
        except yaml.YAMLError as error:
            raise ValueError(f"Invalid YAML in {path}\n{error}") from error
    if suffix == ".toml" and allow_legacy_toml:
        import tomllib

        return tomllib.loads(content), "study.toml", source
    raise ValueError(
        "Use a .py study or a .yaml or .yml study file. TOML is supported with --run-root."
    )
