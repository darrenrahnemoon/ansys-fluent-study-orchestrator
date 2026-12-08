import ast
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from ansys.units import Quantity
from ansys.units.quantity import IncompatibleDimensions

from cfd_workflow.spec import load_study
from cfd_workflow.workbench.meshing import write_mesh_script
from cfd_workflow.workflow.workspace import snapshot_sources
from studies.nosecone.mesh_policy import make_mesh_plan

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone"
BASELINE = Path(__file__).parent / "fixtures" / "nosecone-baseline.yaml"


class PythonStudyTests(unittest.TestCase):
    def test_reference_plan_matches_the_previous_study_and_mesh_requests(self):
        study = load_study(NOSECONE / "study.py")
        self.assertEqual(study.data, yaml.safe_load(BASELINE.read_text(encoding="utf-8")))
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
            snapshot_sources(initial, folder / "run")
            saved = folder / "run" / "source" / "resolved-study.json"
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
            snapshot_sources(replay, folder / "other-group")
            saved.write_text(saved.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "recorded hashes"):
                load_study(saved)

    def test_varying_mesh_controls_split_cad_states_in_workbench_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "part.SLDPRT").touch()
            (folder / "hook.py").write_text("def configure(*args): pass\n", encoding="utf-8")
            entry = folder / "study.py"
            entry.write_text(
                """
from cfd_workflow.spec import StudyDefinition

def mesh_for_geometry(cad):
    return {"recipes": {"medium": {"size_m": cad["diameter"] / 10}}, "calculations": {}}

def define_study():
    return StudyDefinition(
        config={
            "project": {
                "name": "duct", "release": "261", "cad": "part.SLDPRT",
                "fluent_setup": "hook.py", "dimension": "3d", "processors": 2,
            },
            "parameters": {
                "diameter": {"source": "cad", "name": "diameter", "unit": "m"},
                "speed": {"source": "fluent", "name": "speed", "unit": "m/s"},
            },
            "matrix": {"diameter": [1, 2], "speed": [8, 10]},
            "selections": {},
            "mesh": {"medium": {"size_m": 0.1}},
        },
        mesh_for_geometry=mesh_for_geometry,
    )
""",
                encoding="utf-8",
            )
            study = load_study(entry)
            by_cad = study.geometry_groups(study.points(False))
            self.assertEqual([len(points) for points in by_cad.values()], [2, 2])
            snapshot_sources(study, folder / "run")
            replay = load_study(folder / "run" / "source" / "resolved-study.json")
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
