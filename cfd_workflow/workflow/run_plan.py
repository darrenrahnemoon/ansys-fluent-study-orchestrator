"""Persist the case inventory so a resumed run can use its original plan."""

from pathlib import Path
from typing import Annotated, Literal, TypedDict

from pydantic import StringConstraints, TypeAdapter, with_config

from ..files import write_json
from ..spec import DesignPoint, Study
from ..spec.plan import cad_inputs
from ..spec.python_config import RESOLVED_NAME
from .layout import RunLayout
from .workspace import snapshot_sources

type PathId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_-]+$")]


class CasePlan(TypedDict):
    id: PathId
    metadata: dict[str, object]
    points: list[DesignPoint]


@with_config(extra="forbid")
class RunManifest(TypedDict):
    version: Literal[1]
    study: str
    fingerprint: str
    smoke: bool
    input_file: Literal["resolved-study.json"]
    cases: list[CasePlan]


RUN_MANIFEST: TypeAdapter[RunManifest] = TypeAdapter(RunManifest)


def plan_cases(
    study: Study, groups: dict[str, list[DesignPoint]], recipes: list[str]
) -> list[CasePlan]:
    """Put this backend's geometry and mesh groupings in the case metadata."""
    cases = []
    for recipe in recipes:
        for geometry, points in groups.items():
            # Prefix a grouped case with its CAD index. Distinguish shared
            # cases to keep IDs unique even if a recipe resembles a CAD index.
            case_id = f"{geometry or 'shared'}--{recipe}"
            states = {
                tuple(values.items()): values
                for point in points
                if (values := cad_inputs(study.data, point["values"]))
            }
            cases.append(
                CasePlan(
                    id=case_id,
                    metadata={
                        "geometry_group": geometry or None,
                        "refinement": recipe,
                        "cad_states": list(states.values()),
                    },
                    points=points,
                )
            )
    return cases


def register_run(
    layout: RunLayout, study: Study, smoke: bool, cases: list[CasePlan]
) -> Path | None:
    """Commit shared inputs before exposing the run and its case inventory."""
    entry = snapshot_sources(study, layout.inputs)
    manifest: RunManifest
    if layout.manifest.exists():
        manifest = read_run(layout)
        if manifest["study"] != study.data["project"]["name"] or manifest["smoke"] != smoke:
            raise ValueError(f"The study or sweep mode differs from {layout.manifest}.")
        existing = {case["id"]: case for case in manifest["cases"]}
        for case in cases:
            previous = existing.get(case["id"])
            if previous is not None and previous != case:
                raise ValueError(f"Case {case['id']!r} differs from the saved run plan.")
            existing[case["id"]] = case
        if manifest["cases"] == list(existing.values()):
            return entry
        manifest["cases"] = list(existing.values())
    else:
        manifest = {
            "version": 1,
            "study": study.data["project"]["name"],
            "fingerprint": study.fingerprint,
            "smoke": smoke,
            "input_file": RESOLVED_NAME,
            "cases": cases,
        }
    write_json(layout.manifest, manifest)
    return entry


def read_run(layout: RunLayout) -> RunManifest:
    if not layout.manifest.is_file():
        raise ValueError(f"Expected a saved run manifest at {layout.manifest}.")
    return RUN_MANIFEST.validate_json(layout.manifest.read_bytes(), strict=True)
