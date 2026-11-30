import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-whitemodel" / "scripts"
sys.path.insert(0, str(SCRIPTS))


class ShotSpecTests(unittest.TestCase):
    def test_resolve_uses_coverage_not_fixed_metres(self):
        import shot_spec

        plan = shot_spec.resolve_shot(
            {
                "shot_id": "s01",
                "shot_size": "medium",
                "angle": "front",
                "movement": "static",
                "frames": 48,
                "target_point": [0, 0, 1],
            }
        )
        self.assertEqual(plan["frames"], 48)
        self.assertEqual(plan["resolution"], [1344, 768])
        self.assertGreater(plan["camera"]["distance_m"], 3.0)
        self.assertIn("Medium shot", shot_spec.prompt_fragment(plan))

    def test_distance_scales_with_height_and_lens(self):
        import shot_spec

        base = {
            "shot_id": "s",
            "shot_size": "medium",
            "angle": "front",
            "movement": "static",
            "target_point": [0, 0, 1],
        }
        short = shot_spec.resolve_shot({**base, "subject_height": 1.7})
        tall = shot_spec.resolve_shot({**base, "subject_height": 3.4})
        self.assertAlmostEqual(
            tall["camera"]["distance_m"] / short["camera"]["distance_m"], 2.0, places=3
        )
        wide = shot_spec.resolve_shot({**base, "lens_mm": 35})
        long = shot_spec.resolve_shot({**base, "lens_mm": 70})
        self.assertGreater(long["camera"]["distance_m"], wide["camera"]["distance_m"])

    def test_unknown_enum_is_rejected(self):
        import shot_spec

        errors = shot_spec.validate_shot(
            {
                "shot_id": "s",
                "shot_size": "gigantic",
                "angle": "front",
                "movement": "static",
                "target_point": [0, 0, 1],
            }
        )
        self.assertTrue(any("shot_size" in error for error in errors))

    def test_movement_changes_samples(self):
        import shot_spec

        base = {
            "shot_id": "s",
            "shot_size": "medium",
            "angle": "front",
            "target_point": [0, 0, 1],
        }
        push = shot_spec.resolve_shot({**base, "movement": "push_in"})
        distances = [
            ((sample["location"][0] - sample["target"][0]) ** 2
             + (sample["location"][1] - sample["target"][1]) ** 2
             + (sample["location"][2] - sample["target"][2]) ** 2) ** 0.5
            for sample in push["samples"]
        ]
        self.assertLess(distances[-1], distances[0])
        orbit = shot_spec.resolve_shot({**base, "movement": "orbit"})
        self.assertNotAlmostEqual(orbit["samples"][0]["location"][0], orbit["samples"][-1]["location"][0])

    def test_path_overrides_preset_motion(self):
        import shot_spec

        plan = shot_spec.resolve_shot(
            {
                "shot_id": "s",
                "shot_size": "medium",
                "angle": "front",
                "movement": "static",
                "target_point": [0, 0, 1],
                "path": [
                    {"t": 0.0, "position": [0, -5, 2], "target": [0, 0, 1]},
                    {"t": 1.0, "position": [5, 0, 2], "target": [0, 0, 1]},
                ],
            }
        )
        self.assertAlmostEqual(plan["samples"][0]["location"][0], 0.0, places=3)
        self.assertAlmostEqual(plan["samples"][-1]["location"][0], 5.0, places=3)

    def test_follow_target_requires_object(self):
        import shot_spec

        errors = shot_spec.validate_shot(
            {"shot_id": "s", "follow_target": True, "target_point": [0, 0, 1]}
        )
        self.assertTrue(any("follow_target" in error for error in errors))

    def test_foreground_requires_ots_angle(self):
        import shot_spec

        errors = shot_spec.validate_shot(
            {
                "shot_id": "s",
                "foreground_object": "Hero",
                "angle": "front",
                "target_object": "Hero",
            }
        )
        self.assertTrue(any("foreground_object" in error for error in errors))

    def test_follow_target_and_foreground_resolve(self):
        import shot_spec

        plan = shot_spec.resolve_shot(
            {
                "shot_id": "s",
                "shot_size": "medium",
                "angle": "over_shoulder_r",
                "movement": "static",
                "target_object": "Opponent",
                "foreground_object": "Hero",
                "follow_target": True,
            }
        )
        self.assertTrue(plan["camera"]["follow_target"])
        self.assertEqual(plan["camera"]["foreground_object"], "Hero")

    def test_with_target_recomputes_samples_and_height(self):
        import shot_spec

        plan = shot_spec.resolve_shot(
            {
                "shot_id": "s",
                "shot_size": "medium",
                "angle": "front",
                "movement": "static",
                "target_object": "Hero",
            }
        )
        rebound = shot_spec.with_target(plan, [2, 3, 1.2], 2.0)
        self.assertEqual(rebound["camera"]["target_point"], [2.0, 3.0, 1.2])
        self.assertEqual(rebound["camera"]["subject_height"], 2.0)
        self.assertNotEqual(rebound["camera"]["distance_m"], plan["camera"]["distance_m"])

    def test_load_shot_list_reports_duplicates(self):
        import shot_spec

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shots.json"
            path.write_text(
                json.dumps(
                    {
                        "shots": [
                            {"shot_id": "s", "target_point": [0, 0, 1]},
                            {"shot_id": "s", "target_point": [0, 0, 1]},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(shot_spec.ShotSpecError):
                shot_spec.load_shot_list(path)


if __name__ == "__main__":
    unittest.main()
