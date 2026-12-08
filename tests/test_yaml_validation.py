import shutil
import tempfile
import unittest
from pathlib import Path

from cfd_workflow.spec import load_study
from studies.nosecone.fluent_setup.config import read_physics

NOSECONE = Path(__file__).resolve().parents[1] / "studies" / "nosecone"


class YamlValidationTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        study_dir = Path(directory) / "study"
        shutil.copytree(NOSECONE, study_dir, ignore=shutil.ignore_patterns("__pycache__"))
        self.path = study_dir / "study.yaml"
        fixture = Path(__file__).parent / "fixtures" / "nosecone-baseline.yaml"
        self.content = fixture.read_text(encoding="utf-8")
        shutil.copyfile(fixture, self.path)

    def test_schema_reports_nested_errors(self):
        for original, invalid, location in (
            ('release: "261"', "release: 261", r"project\.release"),
            ("height_m: 8.0e-7", "height_m: -8.0e-7", r"mesh\.medium\.inflation\.height_m"),
            ("growth: 1.18", "growht: 1.18", r"mesh\.coarse\.inflation\.growht"),
            ("field: pressure", "other: pressure", r"outputs\.1\.contour\.field"),
            ("angle: [15, 20, 25]", "angle: [15, true, 25]", r"matrix\.angle\.1"),
            ("domain: air", "domain: missing", r"mesh\.coarse\.inflation\.domain"),
        ):
            with self.subTest(invalid=invalid):
                self.path.write_text(self.content.replace(original, invalid, 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, location):
                    load_study(self.path)

    def test_duplicate_keys_and_nonstandard_object_tags_are_rejected(self):
        for invalid, message in (
            (
                self.content.replace("processors: 8", "processors: 8\n  processors: 4", 1),
                "found duplicate key",
            ),
            (
                self.content.replace(
                    "processors: 8", "processors: !!python/object/apply:list []", 1
                ),
                "could not determine a constructor",
            ),
        ):
            with self.subTest(message=message):
                self.path.write_text(invalid, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    load_study(self.path)

    def test_yaml_merge_and_yml_extension_preserve_the_mesh_recipe(self):
        config = self.path.with_suffix(".yml")
        config.write_text(
            self.content.replace(
                "sizing_m: {cone: 0.00424", "sizing_m: &coarse {cone: 0.00424", 1
            ).replace(
                "sizing_m: {cone: 0.003, body: 0.006, axis: 0.012}",
                "sizing_m: {<<: *coarse, cone: 0.003}",
                1,
            ),
            encoding="utf-8",
        )
        study = load_study(config)
        self.assertEqual(study.sources["study.yaml"], config)
        self.assertEqual(
            study.data["mesh"]["medium"].get("sizing_m"),
            {"cone": 0.003, "body": 0.00849, "axis": 0.017},
        )

    def test_nosecone_hook_validates_its_own_physics_mapping(self):
        study = load_study(self.path)
        self.assertEqual(read_physics(study.data.get("physics")).max_iterations, 2500)
        self.path.write_text(
            self.content.replace("temperature_k: 288.15", 'temperature_k: "288.15"', 1),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "temperature_k"):
            read_physics(load_study(self.path).data.get("physics"))
