"""Compose the nosecone example from reusable object-based definitions."""

from pathlib import Path

from ansys.units import Quantity

from cfd_workflow.model import ObjectStudy, StudyModel
from cfd_workflow.model.parameters import Assignment, CasePoint, Sweep
from cfd_workflow.model.project import CadDriver, Dimension, Project

from .conditions import (
    BOUNDARIES,
    CONVERGENCE,
    DIAMETER,
    FREESTREAM_PRESSURE,
    FREESTREAM_TEMPERATURE,
    FREESTREAM_TURBULENCE,
    SOLVER,
)
from .fluent_setup.config import NoseconePhysics
from .fluent_setup.references import CONE_ANGLE, MACH, SCOPES
from .mesh_policy import make_mesh_plan
from .result_plan import DRAG_HISTORY, FLOW_SECTION, OUTPUTS, REPORTS, RESULTS


def define_study() -> ObjectStudy:
    return ObjectStudy(
        StudyModel(
            project=Project(
                name="nosecone",
                release="261",
                cad=Path("geometry/Nosecone CFD XY.SLDPRT"),
                fluent_setup=Path("fluent_setup/__init__.py"),
                dimension=Dimension.AXISYMMETRIC,
                processors=8,
                cad_driver=CadDriver.SOLIDWORKS,
                named_selection_prefix="NS_",
                cad_parameter_prefix="DS_",
            ),
            scopes=SCOPES,
            parameters=(CONE_ANGLE, MACH),
            sweeps=(
                Sweep(
                    parameter=CONE_ANGLE,
                    values=tuple(Quantity(angle, "degree") for angle in (15, 20, 25)),
                ),
                Sweep(
                    parameter=MACH,
                    values=(
                        0.05,
                        0.3,
                        0.6,
                        0.8,
                        0.9,
                        0.95,
                        1.0,
                        1.05,
                        1.1,
                        1.2,
                        1.5,
                        2.0,
                        2.35,
                        3.0,
                    ),
                ),
            ),
            # Defaults describe the first smoke point. Change Mach, then
            # change the included angle at the same Mach to exercise both links.
            smoke=(
                CasePoint(),
                CasePoint(overrides=(Assignment(parameter=MACH, value=2.0),)),
                CasePoint(
                    overrides=(
                        Assignment(parameter=CONE_ANGLE, value=Quantity(25, "degree")),
                        Assignment(parameter=MACH, value=2.0),
                    )
                ),
            ),
            mesh=make_mesh_plan(DIAMETER, Quantity(0.8, "um")),
            boundaries=BOUNDARIES,
            solver=SOLVER,
            surfaces=(FLOW_SECTION,),
            outputs=OUTPUTS,
            reports=REPORTS,
            report_histories=(DRAG_HISTORY,),
            results=RESULTS,
            hook_settings=NoseconePhysics(
                pressure_pa=float(FREESTREAM_PRESSURE.to("Pa").value),
                temperature_k=float(FREESTREAM_TEMPERATURE.to("K").value),
                diameter_m=float(DIAMETER.to("m").value),
                turbulence_intensity_percent=FREESTREAM_TURBULENCE.intensity_percent,
                turbulent_viscosity_ratio=FREESTREAM_TURBULENCE.viscosity_ratio,
                max_iterations=CONVERGENCE.max_iterations,
                sample_every=DRAG_HISTORY.sample_every,
                residual_limit=CONVERGENCE.residual_limit,
                energy_residual_limit=CONVERGENCE.energy_residual_limit
                or CONVERGENCE.residual_limit,
            ),
        ),
    )
