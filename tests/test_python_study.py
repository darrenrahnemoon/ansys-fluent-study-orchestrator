import ast
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ansys.units import Quantity
from ansys.units.quantity import IncompatibleDimensions

from cfd_workflow.spec import load_study
from cfd_workflow.workbench.design_points import design_point_requests
from cfd_workflow.workbench.meshing import write_mesh_script
from cfd_workflow.workflow.workspace import snapshot_sources
from studies.nosecone.fluent_setup.config import read_physics
from studies.nosecone.mesh_policy import make_mesh_plan

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone"


class PythonStudyTests(unittest.TestCase):
    def test_reference_sweep_and_mesh_derivation(self):
        study = load_study(NOSECONE / "study.py")
        self.assertEqual(tuple(study.data["mesh"]), ("coarse", "medium", "fine"))
        physics = read_physics(study.model.hook_settings)
        self.assertEqual(physics.max_iterations, 2500)
        invalid = {**physics.model_dump(), "temperature_k": "288.15"}
        with self.assertRaisesRegex(ValueError, "temperature_k"):
            read_physics(invalid)
        self.assertEqual(
            [len(group) for group in study.geometry_groups(study.points(True)).values()], [2, 1]
        )
        self.assertEqual(len(study.points(False)), 42)
        thickness = study.calculations["medium"][-1]
        self.assertEqual(thickness["unit"], "mm")
        self.assertAlmostEqual(thickness["value"], 2.3907113)

    def test_units_and_diameter_scaling(self):
        height = Quantity(0.8, "um")
        plan = make_mesh_plan(Quantity(127, "mm"), height)
        self.assertEqual(plan, make_mesh_plan(Quantity(0.127, "m"), height))
        doubled = make_mesh_plan(Quantity(254, "mm"), height)
        medium = next(recipe for recipe in doubled if recipe.id == "medium")
        self.assertEqual(medium.global_size.to("m").value, 0.048)
        with self.assertRaisesRegex(ValueError, "finite positive length"):
            make_mesh_plan(Quantity(0, "mm"), height)
        with self.assertRaises(IncompatibleDimensions):
            make_mesh_plan(Quantity(127, "s"), height)

    def test_resolved_snapshot_can_replay_after_the_working_source_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            work = folder / "study"
            shutil.copytree(NOSECONE, work, ignore=shutil.ignore_patterns("__pycache__"))
            initial = load_study(work / "study.py")
            snapshot_sources(initial, folder / "run" / "inputs")
            saved = folder / "run" / "inputs" / "resolved-study.json"
            module = work / "mesh_policy.py"
            module.write_text(
                module.read_text(encoding="utf-8").replace("24 / 127", "25 / 127"),
                encoding="utf-8",
            )
            revised = load_study(work / "study.py")
            self.assertNotEqual(revised.fingerprint, initial.fingerprint)
            self.assertNotEqual(revised.data["mesh"], initial.data["mesh"])
            with patch("cfd_workflow.spec.load.resolve_python", side_effect=AssertionError):
                replay = load_study(saved)
            self.assertEqual(replay.source_hashes, initial.source_hashes)
            self.assertEqual(replay.data, initial.data)
            self.assertEqual(replay.calculations, initial.calculations)
            snapshot_sources(replay, folder / "other-run" / "inputs")
            saved.write_text(saved.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "recorded hashes"):
                load_study(saved)

    def test_varying_mesh_controls_split_cad_states_in_workbench_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "part.SLDPRT").touch()
            entry = folder / "study.py"
            entry.write_text(
                """
from pathlib import Path

from ansys.units import Quantity

from cfd_workflow.model import ObjectStudy, StudyModel
from cfd_workflow.model.mesh import MeshRecipe
from cfd_workflow.model.parameters import FluentExpression, Parameter, Sweep, WorkbenchParameter
from cfd_workflow.model.project import Dimension, Project

diameter = Parameter(id="diameter", default=1, binding=WorkbenchParameter(name="diameter", unit="m"))
speed = Parameter(id="speed", default=8, binding=FluentExpression(name="speed", unit="m/s"))

def mesh(size):
    return (MeshRecipe(id="medium", global_size=Quantity(size, "m")),)

def define_study():
    return ObjectStudy(
        StudyModel(
            project=Project(name="duct", release="261", cad=Path("part.SLDPRT"),
                            dimension=Dimension.THREE_D, processors=2),
            scopes=(),
            parameters=(diameter, speed),
            sweeps=(Sweep(parameter=diameter, values=(1, 2)), Sweep(parameter=speed, values=(8, 10))),
            mesh=mesh(0.1),
        ),
        mesh_for_geometry=lambda values: mesh(values.value(diameter) / 10),
    )
""",
                encoding="utf-8",
            )
            study = load_study(entry)
            by_cad = study.geometry_groups(study.points(False))
            self.assertEqual([len(points) for points in by_cad.values()], [2, 2])
            last = study.points(False)[-1]
            self.assertIs(type(last["values"]["speed"]), int)
            self.assertEqual(
                design_point_requests(study, [last])[0]["expressions"]["speed"], "10 [m/s]"
            )
            snapshot_sources(study, folder / "run" / "inputs")
            replay = load_study(folder / "run" / "inputs" / "resolved-study.json")
            self.assertEqual(replay.geometry_groups(replay.points(False)), by_cad)
            script = folder / "mesh.py"
            write_mesh_script(
                replay,
                "medium",
                script,
                folder / "mesh.json",
                folder / "mesh-error.txt",
                values=by_cad["cad-002"][0]["values"],
            )
            request_line = script.read_text(encoding="utf-8").splitlines()[0]
            request = json.loads(ast.literal_eval(request_line.split(" = ", 1)[1]))
            self.assertEqual(request["recipe"], {"size_m": 0.2})

    def test_loader_requires_a_python_definition_or_current_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            unsupported = folder / "study.txt"
            unsupported.touch()
            with self.assertRaisesRegex(ValueError, "Expected a Python study definition"):
                load_study(unsupported)
            snapshot_sources(load_study(NOSECONE / "study.py"), folder / "inputs")
            saved = folder / "inputs" / "resolved-study.json"
            contents = json.loads(saved.read_bytes())
            contents["version"] = 1
            saved.write_text(json.dumps(contents), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "version"):
                load_study(saved)
