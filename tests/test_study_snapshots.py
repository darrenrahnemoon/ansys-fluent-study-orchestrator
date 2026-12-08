import shutil
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, cast

from cfd_workflow.fluent.hooks import StudyContext, load_hooks
from cfd_workflow.model.parameters import ParameterValues
from cfd_workflow.spec import load_study
from cfd_workflow.workflow.workspace import snapshot_sources

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone"


class StudySnapshotTests(unittest.TestCase):
    def test_packaged_hook_uses_its_own_archived_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "study"
            shutil.copytree(NOSECONE, work, ignore=shutil.ignore_patterns("__pycache__"))
            package = work / "fluent_setup"
            (package / "__init__.py").write_text(
                "def configure_study(solver, context): pass\n"
                "def postprocess_study(solver, context, folder):\n"
                "    from .sample import VALUE\n"
                "    return {'sample': VALUE}\n",
                encoding="utf-8",
            )
            child = package / "sample.py"
            child.write_text("VALUE = 'first'\n", encoding="utf-8")
            study_path = work / "study.py"
            first = load_study(study_path)
            first_run = root / "first" / "inputs"
            first_entry = snapshot_sources(first, first_run)

            # Every hook module contributes to the run identity, including
            # modules imported on demand after Fluent has started.
            child.write_text("VALUE = 'second'\n", encoding="utf-8")
            second = load_study(study_path)
            self.assertNotEqual(first.fingerprint, second.fingerprint)
            with self.assertRaisesRegex(RuntimeError, "source inventory"):
                snapshot_sources(second, first_run)
            second_entry = snapshot_sources(second, root / "second" / "inputs")

            # Imports happen inside the callbacks. Load both snapshots
            # together to exercise separate namespaces through the hook's lifetime.
            with load_hooks(first_entry) as first_hooks, load_hooks(second_entry) as second_hooks:
                assert first_hooks.postprocess_study is not None
                assert second_hooks.postprocess_study is not None
                unused_solver = cast("Solver", object())
                first_context = StudyContext(first.model, {}, ParameterValues({}))
                second_context = StudyContext(second.model, {}, ParameterValues({}))
                self.assertEqual(
                    first_hooks.postprocess_study(unused_solver, first_context, root),
                    {"sample": "first"},
                )
                self.assertEqual(
                    second_hooks.postprocess_study(unused_solver, second_context, root),
                    {"sample": "second"},
                )

            assert first_entry is not None
            archived_extra = first_entry.parent / "unplanned.py"
            archived_extra.write_text("EXTRA = True\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "unplanned Python modules"):
                snapshot_sources(first, first_run)

    def test_standalone_hook_is_loaded_from_the_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "study"
            shutil.copytree(NOSECONE, work, ignore=shutil.ignore_patterns("__pycache__"))
            study_path = work / "study.py"
            study_path.write_text(
                study_path.read_text(encoding="utf-8").replace(
                    "fluent_setup/__init__.py", "setup.py"
                ),
                encoding="utf-8",
            )
            (work / "setup.py").write_text(
                "def configure_study(solver, context): pass\n", encoding="utf-8"
            )
            entry = snapshot_sources(load_study(study_path), root / "run" / "inputs")
            assert entry is not None
            self.assertEqual(entry.name, "fluent_setup.py")
            with load_hooks(entry) as hook:
                self.assertIsNotNone(hook.configure_study)
                self.assertIsNone(hook.postprocess_study)

    def test_hook_requires_the_object_based_entry_point(self):
        with tempfile.TemporaryDirectory() as directory:
            hook = Path(directory) / "setup.py"
            hook.write_text("def unrelated(): pass\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must define configure_study"):
                with load_hooks(hook):
                    self.fail("An invalid hook was loaded")
