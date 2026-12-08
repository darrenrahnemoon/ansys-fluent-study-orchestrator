"""Exercise the run layout with fake native stages and real manifests."""

import json
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from cfd_workflow.__main__ import main
from cfd_workflow.commands import WorkflowCommand
from cfd_workflow.files import write_json
from cfd_workflow.fluent.hooks import FluentHooks
from cfd_workflow.spec import load_study
from cfd_workflow.workflow.collect import collect_design_points
from cfd_workflow.workflow.layout import RunLayout
from cfd_workflow.workflow.run_plan import plan_cases, read_run, register_run
from cfd_workflow.workflow.runner import execute, read_case
from cfd_workflow.workflow.workspace import ProjectState

STUDY = Path(__file__).resolve().parents[1] / "studies" / "nosecone" / "study.py"


class RunLayoutTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.layout = RunLayout(Path(directory) / "run")
        self.study = load_study(STUDY)
        groups = self.study.geometry_groups(self.study.points(True))
        self.plans = plan_cases(self.study, groups, ["medium"])
        self.hook = register_run(self.layout, self.study, True, self.plans)

    def test_resume_reads_shared_inputs_and_uses_saved_cases_by_default(self):
        manifest = read_run(self.layout)
        self.assertEqual(manifest["cases"], self.plans)
        self.assertEqual(len(list(self.layout.root.rglob("input.SLDPRT"))), 1)
        command = ["cfd_workflow", "collect", "--run-root", str(self.layout.root)]
        with patch.object(sys, "argv", command), patch.object(sys, "platform", "win32"):
            with patch("cfd_workflow.__main__.drive_run", return_value=0) as drive:
                self.assertEqual(main(), 0)
        resumed, layout, smoke, cases, _ = drive.call_args.args
        self.assertEqual(layout, self.layout)
        self.assertTrue(smoke)
        self.assertEqual(cases, self.plans)
        self.assertEqual(resumed.path, self.layout.inputs / "resolved-study.json")

    def test_failed_build_stays_available_and_only_ready_attempt_becomes_active(self):
        case = self.layout.case(self.plans[0]["id"])
        args = Namespace(command=WorkflowCommand.BUILD)
        client = Mock()
        project = {
            "project": "native/model.wbpj",
            "linked_cad": "native/linked.SLDPRT",
            "system": "FFF",
            "zones": {},
        }
        with (
            patch("cfd_workflow.workflow.runner.run_lock", return_value=nullcontext()),
            patch("cfd_workflow.workflow.runner.journal"),
            patch(
                "cfd_workflow.workflow.runner.build",
                side_effect=[RuntimeError("build failed"), project],
            ) as build,
        ):
            with self.assertRaisesRegex(RuntimeError, "build failed"):
                execute(self.study, self.layout, self.plans[0], self.hook, args, client)
            self.assertIsNone(read_case(case, self.plans[0])["active_attempt"])
            execute(self.study, self.layout, self.plans[0], self.hook, args, client)
            execute(self.study, self.layout, self.plans[0], self.hook, args, None)
        state = read_case(case, self.plans[0])
        active = state["active_attempt"]
        assert active is not None
        self.assertEqual(state.get("project"), project)
        self.assertEqual(build.call_count, 2)
        attempts = [
            json.loads(path.read_text())["status"]
            for path in case.root.glob("attempts/*/attempt.json")
        ]
        self.assertCountEqual(attempts, ["failed", "built"])
        self.assertEqual(case.attempt(active).asset(project["project"]).name, "model.wbpj")
        with self.assertRaises(ValueError):
            case.attempt("../outside")

    def test_recollection_indexes_only_the_current_batch_and_keeps_native_assets(self):
        case = self.layout.case(self.plans[0]["id"])
        attempt = case.attempt("a01")
        stage = attempt.stage("solve")
        stage.mkdir(parents=True)
        native = attempt.native / "model_files" / "dp0" / "FFF" / "Fluent"
        native.mkdir(parents=True)
        (native / "case.cas.h5").touch()
        (native / "case.dat.h5").touch()
        write_json(
            stage / "design-points.json",
            {
                "points": [
                    {
                        "id": "point-0001",
                        "values": {"mach": 0.3},
                        "workbench_name": "0",
                        "retained": True,
                        "up_to_date": True,
                    },
                ]
            },
        )
        state: ProjectState = {
            "project": "native/model.wbpj",
            "linked_cad": "native/linked.SLDPRT",
            "system": "FFF",
            "zones": {},
        }
        solver = Mock()
        solver.settings.parameters.input_parameters.expression.get_state.return_value = {
            "M_inf": {"value": 0.3},
        }

        def generate(solver, study, folder, hook, zones, values, residual):
            plots = folder / "plots"
            plots.mkdir()
            (plots / "pressure.png").write_bytes(b"fixture")
            return {"metrics": {}, "errors": {}}

        with (
            patch("cfd_workflow.workflow.collect.launch_fluent", return_value=solver),
            patch("cfd_workflow.workflow.collect.collect", side_effect=generate) as collect,
        ):
            collect_design_points(self.study, case, attempt, state, FluentHooks())
            first = json.loads((case.results / "index.json").read_text())
            collect.side_effect = RuntimeError("re-export failed")
            with self.assertRaisesRegex(RuntimeError, "Incomplete update or collection"):
                collect_design_points(self.study, case, attempt, state, FluentHooks())
        second = json.loads((case.results / "index.json").read_text())
        self.assertNotEqual(first["collection"], second["collection"])
        self.assertEqual(second["attempt"], "a01")
        self.assertEqual(second["points"][0]["generated_files"], [])
        self.assertTrue((case.root / first["points"][0]["generated_files"][0]).is_file())
        self.assertTrue((case.root / second["points"][0]["artifacts"]["case"]).is_file())
        self.assertEqual(solver.exit.call_count, 2)
