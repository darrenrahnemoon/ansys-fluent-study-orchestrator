"""Exercise object identity, typed settings, and a declarative 3D replay."""

import json
import tempfile
import unittest
from pathlib import Path

from ansys.units import Quantity
from pydantic import ValidationError

from cfd_workflow.fluent.hooks import load_hooks
from cfd_workflow.model.geometry import Body, Edge, Face, NamedSelection
from cfd_workflow.model.mesh import Inflation, MeshRecipe, ScopedSizing
from cfd_workflow.model.parameters import FluentExpression, Parameter, SolidWorksGlobal
from cfd_workflow.model.project import Dimension, Project
from cfd_workflow.model.solver.boundaries import PressureOutlet
from cfd_workflow.model.study import StudyModel
from cfd_workflow.spec import load_study
from cfd_workflow.workflow.workspace import snapshot_sources

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone" / "study.py"


class ObjectGraphTests(unittest.TestCase):
    def test_replay_interns_scope_parameter_surface_and_report_references(self):
        study = load_study(NOSECONE)
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            snapshot_sources(study, folder)
            saved = folder / "source" / "resolved-study.json"
            archive = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(archive["version"], 2)
            self.assertEqual(archive["objects"]["mesh"][0]["inflation"]["walls"], ["cone", "body"])
            self.assertEqual(archive["objects"]["sweeps"][0]["parameter"], "angle")
            graph = load_study(saved).model
            assert graph is not None
            scope = next(item for item in graph.scopes if item.id == "cone")
            parameter = next(item for item in graph.parameters if item.id == "angle")
            inflation = graph.mesh[0].inflation
            assert inflation is not None
            self.assertIs(inflation.walls[0], scope)
            self.assertIs(graph.mesh[0].sizing[0].scope, scope)
            self.assertIs(graph.outputs[-1].surfaces[0], scope)
            self.assertIs(graph.reports[0].scopes[0], scope)
            self.assertIs(graph.report_histories[0].reports[0], graph.reports[0])
            self.assertIs(graph.outputs[0].surfaces[0], graph.surfaces[0])
            self.assertIs(graph.sweeps[0].parameter, parameter)
            self.assertIs(graph.smoke[2].overrides[0].parameter, parameter)

    def test_foreign_objects_and_dimension_mismatches_fail_at_authoring(self):
        fluid = Body(id="duct", selection=NamedSelection(name="CAD_DUCT"))
        wall = Face(id="wall", selection=NamedSelection(name="CAD_WALL"))
        edge = Edge(id="seam", selection=NamedSelection(name="CAD_SEAM"))
        clone = Face(id=wall.id, selection=wall.selection)
        project = Project(
            name="duct",
            release="261",
            cad=Path("duct.SLDPRT"),
            dimension=Dimension.THREE_D,
            processors=2,
        )
        inlet = Parameter(id="speed", default=10, binding=FluentExpression(name="U_in", unit="m/s"))
        # A lookalike with the same ID is still a second object. Every consumer
        # should link to the one registered declaration.
        with self.assertRaisesRegex(ValidationError, "must use the registered object"):
            StudyModel(
                project=project,
                scopes=(fluid, wall),
                parameters=(inlet,),
                mesh=(
                    MeshRecipe(
                        id="base",
                        global_size=Quantity(5, "mm"),
                        sizing=(ScopedSizing(scope=clone, size=Quantity(1, "mm")),),
                    ),
                ),
            )
        with self.assertRaisesRegex(ValidationError, "Duplicate object ID"):
            StudyModel(
                project=project,
                scopes=(fluid, wall, clone),
                parameters=(inlet,),
                mesh=(MeshRecipe(id="base", global_size=Quantity(5, "mm")),),
            )
        with self.assertRaisesRegex(ValidationError, "needs face walls"):
            StudyModel(
                project=project,
                scopes=(fluid, edge),
                parameters=(inlet,),
                mesh=(
                    MeshRecipe(
                        id="base",
                        global_size=Quantity(5, "mm"),
                        inflation=Inflation(
                            domain=fluid,
                            walls=(edge,),
                            first_height=Quantity(0.1, "mm"),
                            layers=10,
                            growth=1.2,
                        ),
                    ),
                ),
            )

    def test_parameter_converts_to_native_units(self):
        angle = Parameter(
            id="angle",
            default=Quantity(20, "degree"),
            binding=SolidWorksGlobal(name="D_angle", unit="degree"),
        )
        self.assertAlmostEqual(angle.native_value(Quantity(0.5, "rad")), 28.64788975654116)
        with self.assertRaisesRegex(ValueError, "Incompatible units"):
            angle.native_value(Quantity(2, "m"))
        mach = Parameter(id="mach", default=0.3, binding=FluentExpression(name="M"))
        self.assertAlmostEqual(mach.native_value(Quantity(0.7, "")), 0.7)
        with self.assertRaises(ValidationError):
            Parameter(id="bad", default=True, binding=FluentExpression(name="bad"))

    def test_laminar_pressure_outlet_has_no_thermal_or_turbulence_requirements(self):
        outlet = Face(id="outlet", selection=NamedSelection(name="CAD_OUTLET"))
        boundary = PressureOutlet(scopes=(outlet,), gauge_pressure=Quantity(0, "Pa"))
        self.assertIsNone(boundary.backflow_temperature)
        self.assertIsNone(boundary.turbulence)

    def test_declarative_3d_study_can_resolve_mesh_with_no_fluent_hook(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "duct.SLDPRT").touch()
            entry = folder / "study.py"
            entry.write_text(
                """
from ansys.units import Quantity
from pathlib import Path
from cfd_workflow.model import ObjectStudy, StudyModel
from cfd_workflow.model.geometry import Face, NamedSelection
from cfd_workflow.model.mesh import MeshRecipe, ScopedSizing
from cfd_workflow.model.parameters import Parameter, Sweep, WorkbenchParameter
from cfd_workflow.model.project import Dimension, Project
from cfd_workflow.model.solver.boundaries import AdiabaticWall

wall = Face(id="wall", selection=NamedSelection(name="CAD_WALL"))
width = Parameter(id="width", default=5, binding=WorkbenchParameter(name="Width", unit="mm"))

def mesh(size):
    return (MeshRecipe(id="base", global_size=Quantity(size, "mm"),
                       sizing=(ScopedSizing(scope=wall, size=Quantity(size / 2, "mm")),)),)

def define_study():
    model = StudyModel(
        project=Project(name="duct", release="261", cad=Path("duct.SLDPRT"),
                        dimension=Dimension.THREE_D, processors=2),
        scopes=(wall,), parameters=(width,), sweeps=(Sweep(parameter=width, values=(5, 10)),),
        boundaries=(AdiabaticWall(scopes=(wall,)),), mesh=mesh(5),
    )
    return ObjectStudy(model, mesh_for_geometry=lambda values: mesh(values.value(width)))
""",
                encoding="utf-8",
            )
            study = load_study(entry)
            self.assertEqual(study.dimension, 3)
            self.assertEqual(
                list(study.geometry_groups(study.points(False))), ["cad-001", "cad-002"]
            )
            self.assertIsNone(snapshot_sources(study, folder / "run"))
            with load_hooks(None) as hooks:
                self.assertIsNone(hooks.configure_study)
            replay = load_study(folder / "run" / "source" / "resolved-study.json")
            second = replay.points(False)[1]
            self.assertEqual(replay.mesh_plan(second["values"])["recipes"]["base"]["size_m"], 0.01)
