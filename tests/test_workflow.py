import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from cfd_workflow import fluent
from cfd_workflow.spec import load_study
from cfd_workflow.workflow import (
    design_point_requests,
    fluent_update_info,
    journal,
    retained_solution,
)

STUDY = Path(__file__).resolve().parents[1] / "studies" / "nosecone" / "study.py"


class StudyTests(unittest.TestCase):
    def test_nosecone_matrix_and_smoke_isolate_parameters(self):
        study = load_study(STUDY)
        self.assertEqual(study.dimension, 2)
        self.assertEqual(len(study.points(False)), 42)
        points = study.points(True)
        self.assertEqual([p["values"]["angle"] for p in points], [20, 20, 25])
        self.assertEqual([p["values"]["mach"] for p in points], [0.3, 2.0, 2.0])
        self.assertEqual([len(group) for group in study.geometry_groups(points).values()], [2, 1])
        self.assertEqual(design_point_requests(study, points)[0]["expressions"], {"mach": "0.3"})

    def test_other_study_can_supply_3d_geometry_and_dimensioned_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            sample = Path(directory) / "study.yaml"
            (sample.parent / "shape.SLDPRT").write_bytes(b"fixture only")
            (sample.parent / "setup.py").write_text(
                "def configure(solver, spec, zones): pass\n", encoding="utf-8"
            )
            sample.write_text(
                """
project:
  name: duct
  release: "261"
  cad: shape.SLDPRT
  fluent_setup: setup.py
  dimension: 3d
  processors: 2
parameters:
  speed:
    source: fluent
    name: U_in
    unit: m/s
matrix:
  speed: [8, 10]
selections:
  inlet:
    names: [NS_INLET]
    kind: face
    fluent_type: velocity-inlet
mesh:
  medium:
    size_m: 0.02
    sizing_m: {inlet: 0.01}
""",
                encoding="utf-8",
            )
            study = load_study(sample)
            self.assertEqual(study.dimension, 3)
            self.assertIs(type(study.points(False)[1]["values"]["speed"]), int)
            self.assertEqual(
                design_point_requests(study, study.points(False))[1]["expressions"],
                {"speed": "10 [m/s]"},
            )
            sample.write_text(
                sample.read_text().replace("inlet: 0.01", "other: 0.01"), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Unknown sizing selection"):
                load_study(sample)

    def test_zone_resolution_rejects_ambiguous_aliases(self):
        self.assertEqual(fluent.resolve_name(["ns_wall"], ["NS_WALL"], "wall"), "ns_wall")
        with self.assertRaisesRegex(RuntimeError, "Expected one Fluent match"):
            fluent.resolve_name(["ns_wall", "wall"], ["NS_WALL", "wall"], "wall")


class NativeArtifactTests(unittest.TestCase):
    def test_fluent_receipt_requires_a_completed_calculation_and_update(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "SolutionResult.xml"
            success = "<event><EventName>CALCULATION-COMPLETE</EventName></event><event><EventName>UpdateFinished</EventName></event>"
            receipt.write_text(success, encoding="utf-8")
            self.assertTrue(fluent_update_info(receipt)["completed"])
            receipt.write_text(
                success + "<event><EventName>ErrorMessage</EventName></event>", encoding="utf-8"
            )
            self.assertFalse(fluent_update_info(receipt)["completed"])

    def test_retained_matching_ignores_setup_case_when_solved_case_is_present(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ("FFF-Setup-Output.cas.h5", "FFF-1.cas.h5", "FFF-1.dat.h5"):
                (folder / name).touch()
            result = retained_solution(folder)
            self.assertEqual(result["case"].name, "FFF-1.cas.h5")
            self.assertEqual(result["data"].name, "FFF-1.dat.h5")
            (folder / "FFF-1.dat.h5").rename(folder / "FFF-1-00165.dat.h5")
            self.assertEqual(retained_solution(folder)["case"].name, "FFF-1.cas.h5")
            (folder / "FFF-1.cas.h5").unlink()
            self.assertEqual(retained_solution(folder)["case"].name, "FFF-Setup-Output.cas.h5")
            (folder / "stale.dat.h5").touch()
            with self.assertRaisesRegex(RuntimeError, "Expected one final Fluent data file"):
                retained_solution(folder)

    def test_journal_does_not_read_a_stale_receipt_after_a_vendor_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            previous = folder / "design-points.json"
            previous.write_text('{"points": ["previous"]}', encoding="utf-8")
            client = SimpleNamespace(run_script_string=Mock(return_value=None))
            with self.assertRaisesRegex(
                RuntimeError, "Workbench did not complete the update journal"
            ):
                journal(client, folder, "update", response_path=previous)
            self.assertEqual(
                json.loads(previous.read_text(encoding="utf-8")), {"points": ["previous"]}
            )
            self.assertIn("dispatch(request)", (folder / "update.wbjn").read_text(encoding="utf-8"))

    def test_host_journal_registers_one_baseline_and_resumes_matching_design_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            study = replace(load_study(STUDY), model=None)
            study.data["project"]["cad_driver"] = "workbench"
            params = [
                SimpleNamespace(Name="P1", DisplayText="nosecone_angle", IsOutput=False),
                SimpleNamespace(Name="P2", DisplayText="M_inf", IsOutput=False),
            ]
            active = SimpleNamespace(
                Name="0",
                Note="",
                IsUpToDate=False,
                HasValidRetainedData=False,
                SetParameterExpression=Mock(),
            )
            points = [active]

            def create(Retained):
                point = SimpleNamespace(
                    Name=str(len(points)),
                    Note="",
                    IsUpToDate=False,
                    HasValidRetainedData=False,
                    SetParameterExpression=Mock(),
                    Retained=Retained,
                )
                points.append(point)
                return point

            vendor = SimpleNamespace(
                GetAllParameters=lambda: params,
                GetAllDesignPoints=lambda: points,
                GetDesignPoint=lambda Name: active,
                CreateDesignPoint=create,
                ExportAllDesignPointsData=Mock(),
            )
            update = Mock()

            def run(code, log_level):
                scope = {"Parameters": vendor, "Save": Mock(), "UpdateAllDesignPoints": update}
                exec(compile(code, "test-workbench", "exec"), scope)
                return json.loads(scope["wb_script_result"])

            client = SimpleNamespace(run_script_string=run)
            inputs = {
                "parameters": study.data["parameters"],
                "points": design_point_requests(study, study.points(True)),
            }
            first = journal(client, folder, "register", **inputs)
            self.assertEqual([item["workbench_name"] for item in first["points"]], ["0", "1", "2"])
            self.assertEqual(active.SetParameterExpression.call_count, 2)
            self.assertTrue(points[2].Retained)
            self.assertEqual(journal(client, folder, "register", **inputs), first)
            self.assertEqual(active.SetParameterExpression.call_count, 2)
            active.IsUpToDate = True
            journal(
                client, folder, "update", parameter_table=str(folder / "parameters.csv"), **inputs
            )
            submitted = [call.kwargs["DesignPoints"] for call in update.call_args_list]
            self.assertEqual(submitted, [[points[1]], [points[2]]])


if __name__ == "__main__":
    unittest.main()
