import shutil
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, cast

from cfd_workflow.fluent.hooks import load_hooks
from cfd_workflow.spec import load_study
from cfd_workflow.workflow.workspace import snapshot_sources

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone"
LEGACY_YAML = Path(__file__).parent / "fixtures" / "nosecone-baseline.yaml"


class StudySnapshotTests(unittest.TestCase):
    def test_packaged_hook_uses_its_own_archived_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "study"
            shutil.copytree(NOSECONE, work, ignore=shutil.ignore_patterns("__pycache__"))
            package = work / "fluent_setup"
            (package / "__init__.py").write_text(
                "def configure(solver, spec, zones): pass\n"
                "def postprocess(solver, spec, zones, values, folder):\n"
                "    from .sample import VALUE\n"
                "    return {'sample': VALUE}\n",
                encoding="utf-8",
            )
            child = package / "sample.py"
            child.write_text("VALUE = 'first'\n", encoding="utf-8")
            study_path = work / "study.yaml"
            shutil.copyfile(LEGACY_YAML, study_path)
            first = load_study(study_path)
            first_run = root / "first"
            first_entry = snapshot_sources(first, first_run)

            # An edit to a child changes the run identity even when the
            # hook entry and YAML bytes match the previous snapshot.
            child.write_text("VALUE = 'second'\n", encoding="utf-8")
            second = load_study(study_path)
            self.assertNotEqual(first.fingerprint, second.fingerprint)
            with self.assertRaisesRegex(RuntimeError, "source inventory"):
                snapshot_sources(second, first_run)
            second_entry = snapshot_sources(second, root / "second")

            # Imports happen inside the callbacks. Load both snapshots
            # together to exercise separate namespaces through the hook's lifetime.
            with load_hooks(first_entry) as first_hooks, load_hooks(second_entry) as second_hooks:
                assert first_hooks.postprocess is not None
                assert second_hooks.postprocess is not None
                unused_solver = cast("Solver", object())
                self.assertEqual(
                    first_hooks.postprocess(unused_solver, first.data, {}, {}, root),
                    {"sample": "first"},
                )
                self.assertEqual(
                    second_hooks.postprocess(unused_solver, second.data, {}, {}, root),
                    {"sample": "second"},
                )

            archived_extra = first_entry.parent / "unplanned.py"
            archived_extra.write_text("EXTRA = True\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "unplanned Python modules"):
                snapshot_sources(first, first_run)

    def test_standalone_hook_keeps_the_existing_snapshot_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "study"
            shutil.copytree(NOSECONE, work, ignore=shutil.ignore_patterns("__pycache__"))
            study_path = work / "study.yaml"
            study_path.write_text(
                LEGACY_YAML.read_text(encoding="utf-8").replace(
                    "fluent_setup/__init__.py", "older_hook.py"
                ),
                encoding="utf-8",
            )
            (work / "older_hook.py").write_text(
                "def configure(solver, spec, zones): pass\n", encoding="utf-8"
            )
            entry = snapshot_sources(load_study(study_path), root / "run")
            self.assertEqual(entry.name, "fluent_setup.py")
            with load_hooks(entry) as hook:
                self.assertIsNone(hook.postprocess)

    def test_legacy_resume_loads_the_files_from_an_archived_source(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "source"
            source.mkdir()
            (source / "input.SLDPRT").write_bytes(b"fixture only")
            hook = source / "fluent_setup.py"
            hook.write_text("def configure(solver, spec, zones): pass\n", encoding="utf-8")
            config = source / "study.toml"
            config.write_text(
                """
[project]
name = "duct"
release = "261"
cad = "geometry/original.SLDPRT"
fluent_setup = "setup.py"
dimension = "3d"
processors = 2
[parameters.speed]
source = "fluent"
name = "U_in"
[matrix]
speed = [8]
[selections]
[mesh.medium]
size_m = 0.02
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "TOML is supported with --run-root"):
                load_study(config)
            study = load_study(config, allow_legacy_toml=True)
            self.assertEqual(study.cad, source / "input.SLDPRT")
            self.assertEqual(snapshot_sources(study, folder), hook)
            self.assertTrue((source / "hashes.json").is_file())
            self.assertFalse((source / "study.yaml").exists())
